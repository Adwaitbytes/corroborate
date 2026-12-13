"""One cached Haiku call per chunk turns the corpus into findings, entity mentions and generic triples.

Extraction sees only the study title and chunk text, never questions or answers, so the graph cannot leak labels.
Run: `python -m bench.graph.extract [--estimate] [--limit N]`.
"""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import cast

from bench.chunking import chunk_study
from bench.dataset import load_medevidence
from bench.graph.model import (
    DIRECTIONS,
    ENTITY_KINDS,
    ChunkExtraction,
    EntityKind,
    Finding,
    JsonObject,
    Mention,
    Triple,
    finding_from_json,
    write_extractions,
)
from bench.graph.paths import (
    FINDINGS_JSONL,
    LLM_CACHE,
    PROMPTS_DIR,
    dataset_path,
    load_env,
)
from bench.llm_cache import AnthropicBackend, CachedLLM, LLMRequest
from bench.types import Chunk

EXTRACTION_MODEL = "claude-haiku-5-5"
PROMPT_FILE = PROMPTS_DIR / "extract_v1.txt"
# Haiku 5.5 thinks adaptively by default and thinking tokens count against max_tokens, so leave headroom.
MAX_TOKENS = 8000
HAIKU_INPUT_USD_PER_MTOK = 0.10
HAIKU_OUTPUT_USD_PER_MTOK = 0.50
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")
_SPACE = re.compile(r"\s+")


def load_prompt() -> tuple[str, str]:
    raw = PROMPT_FILE.read_text(encoding="utf-8")
    _, rest = raw.split("=== SYSTEM ===\n", 1)
    system, user = rest.split("=== USER ===\n", 1)
    return system.strip(), user


def build_request(chunk: Chunk, system: str, user_template: str) -> LLMRequest:
    prompt = user_template.format(study_title=chunk.study_title, chunk_text=chunk.text)
    return LLMRequest(
        model=EXTRACTION_MODEL, system=system, prompt=prompt, max_tokens=MAX_TOKENS
    )


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    return (
        input_tokens * HAIKU_INPUT_USD_PER_MTOK
        + output_tokens * HAIKU_OUTPUT_USD_PER_MTOK
    ) / 1_000_000


def verbatim_span(quote: str, text: str) -> str | None:
    """Return the chunk's own span for a quote, tolerating only case and whitespace drift."""
    needle = _SPACE.sub(" ", quote).strip().strip("\"'")
    if not needle:
        return None
    if needle in text:
        return needle
    lowered = text.lower()
    # Index mapping below assumes lower() keeps length, which fails for a few Unicode letters.
    if len(lowered) != len(text):
        return None
    start = lowered.find(needle.lower())
    return text[start : start + len(needle)] if start >= 0 else None


def _parse_json(text: str) -> JsonObject | None:
    stripped = _FENCE.sub("", text.strip())
    start, end = stripped.find("{"), stripped.rfind("}")
    if start < 0 or end <= start:
        return None
    body = stripped[start : end + 1]
    # Haiku sometimes closes the last flat object with one brace too many ('}}]}' or a final '}}'). Our schema
    # never nests objects inside array items, so these repairs cannot change a well-formed answer.
    candidates = (
        body,
        body.replace("}}]", "}]"),
        body[:-1] + "]}" if body.endswith("}}") else body,
    )
    for candidate in candidates:
        try:
            value: object = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        return cast(JsonObject, value) if isinstance(value, dict) else None
    return None


def _items(obj: JsonObject, key: str) -> list[JsonObject]:
    value = obj.get(key)
    if not isinstance(value, list):
        return []
    return [
        cast(JsonObject, item)
        for item in cast(list[object], value)
        if isinstance(item, dict)
    ]


def _text(obj: JsonObject, key: str) -> str:
    value = obj.get(key)
    return value.strip() if isinstance(value, str) else ""


def parse_response(
    text: str, chunk: Chunk, input_tokens: int, output_tokens: int
) -> ChunkExtraction:
    parsed = _parse_json(text)
    findings: list[Finding] = []
    mentions: list[Mention] = []
    triples: list[Triple] = []
    dropped = 0
    if parsed is not None:
        for raw in _items(parsed, "findings"):
            if raw.get("direction") not in DIRECTIONS or not _text(raw, "outcome"):
                continue
            span = verbatim_span(_text(raw, "quote"), chunk.text)
            if span is None:
                dropped += 1
                continue
            findings.append(
                finding_from_json(
                    raw
                    | {
                        "finding_id": f"{chunk.chunk_id}#{len(findings)}",
                        "study_id": chunk.study_id,
                        "chunk_id": chunk.chunk_id,
                        "quote": span,
                    }
                )
            )
        for raw in _items(parsed, "entities"):
            name, kind = _text(raw, "name"), _text(raw, "type")
            if name:
                mentions.append(
                    Mention(
                        name,
                        cast(EntityKind, kind if kind in ENTITY_KINDS else "other"),
                    )
                )
        for raw in _items(parsed, "triples"):
            subject, relation, obj = (
                _text(raw, "subject"),
                _text(raw, "relation"),
                _text(raw, "object"),
            )
            if subject and relation and obj:
                triples.append(Triple(subject, relation, obj))
    return ChunkExtraction(
        chunk_id=chunk.chunk_id,
        study_id=chunk.study_id,
        findings=tuple(findings),
        mentions=tuple(mentions),
        triples=tuple(triples),
        dropped_quotes=dropped,
        parse_ok=parsed is not None,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )


def extract_chunks(
    chunks: list[Chunk], llm: CachedLLM, *, workers: int = 8
) -> tuple[list[ChunkExtraction], list[tuple[str, str]]]:
    """Returns extractions in input order plus (chunk_id, error) for calls that failed; reruns hit the cache."""
    system, user = load_prompt()
    results: dict[str, ChunkExtraction] = {}
    failures: list[tuple[str, str]] = []

    def run(chunk: Chunk) -> ChunkExtraction:
        response = llm.complete(build_request(chunk, system, user))
        return parse_response(
            response.text, chunk, response.input_tokens, response.output_tokens
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(run, chunk): chunk for chunk in chunks}
        for done, future in enumerate(as_completed(futures), 1):
            chunk = futures[future]
            try:
                results[chunk.chunk_id] = future.result()
            except Exception as error:  # noqa: BLE001 - one failed call must not lose the other results
                failures.append((chunk.chunk_id, f"{type(error).__name__}: {error}"))
            if done % 100 == 0:
                print(f"  {done}/{len(chunks)} chunks", file=sys.stderr)
    return [results[c.chunk_id] for c in chunks if c.chunk_id in results], failures


def corpus_chunks() -> list[Chunk]:
    data = load_medevidence(dataset_path())
    return [
        chunk
        for study_id in sorted(data.studies)
        for chunk in chunk_study(data.studies[study_id])
    ]


def estimate(chunks: list[Chunk]) -> float:
    """Upper-bound estimate: ~1.3 tokens per word of prompt, and a generous 1,500 output tokens per chunk."""
    system, user = load_prompt()
    words = sum(
        len(build_request(c, system, user).prompt.split()) + len(system.split())
        for c in chunks
    )
    return cost_usd(int(words * 1.3), 1_500 * len(chunks))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--estimate", action="store_true", help="print the cost estimate and exit"
    )
    parser.add_argument(
        "--limit", type=int, default=0, help="extract only the first N chunks"
    )
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--budget-usd", type=float, default=15.0)
    args = parser.parse_args()
    chunks = corpus_chunks()
    if args.limit:
        chunks = chunks[: args.limit]
    upper = estimate(chunks)
    print(
        f"{len(chunks)} chunks; estimated upper-bound cost ${upper:.2f} ({EXTRACTION_MODEL})"
    )
    if args.estimate:
        return 0
    if upper > args.budget_usd:
        print(
            f"estimate exceeds budget ${args.budget_usd:.2f}; refusing to run",
            file=sys.stderr,
        )
        return 2
    load_env()
    llm = CachedLLM(LLM_CACHE, AnthropicBackend())
    extractions, failures = extract_chunks(chunks, llm, workers=args.workers)
    write_extractions(FINDINGS_JSONL, extractions)
    tokens_in = sum(e.input_tokens for e in extractions)
    tokens_out = sum(e.output_tokens for e in extractions)
    print(
        json.dumps(
            {
                "chunks": len(extractions),
                "failed": len(failures),
                "parse_failures": sum(not e.parse_ok for e in extractions),
                "findings": sum(len(e.findings) for e in extractions),
                "dropped_non_verbatim_quotes": sum(
                    e.dropped_quotes for e in extractions
                ),
                "mentions": sum(len(e.mentions) for e in extractions),
                "triples": sum(len(e.triples) for e in extractions),
                "input_tokens": tokens_in,
                "output_tokens": tokens_out,
                "cost_usd": round(cost_usd(tokens_in, tokens_out), 4),
            },
            indent=2,
        )
    )
    for chunk_id, error in failures:
        print(f"FAILED {chunk_id}: {error}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

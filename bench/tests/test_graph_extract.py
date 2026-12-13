import json
from pathlib import Path

from bench.graph.extract import (
    HAIKU_INPUT_USD_PER_MTOK,
    HAIKU_OUTPUT_USD_PER_MTOK,
    build_request,
    cost_usd,
    extract_chunks,
    load_prompt,
    parse_response,
)
from bench.graph.model import read_extractions, write_extractions
from bench.llm_cache import CachedLLM, LLMRequest, LLMResponse
from bench.types import Chunk

CHUNK = Chunk(
    chunk_id="s1:0",
    study_id="s1",
    study_title="Drains after hysterectomy",
    study_date="2007-05-01",
    text="No difference in the incidence of postoperative lymphocyst formation was found between the two arms (n=234).",
    n_tokens=17,
)


def _response(findings: list[dict[str, object]]) -> str:
    return json.dumps(
        {
            "findings": findings,
            "entities": [
                {"name": "drainage", "type": "intervention"},
                {"name": "x", "type": "bogus"},
            ],
            "triples": [
                {
                    "subject": "drainage",
                    "relation": "did not change",
                    "object": "lymphocyst formation",
                }
            ],
        }
    )


def _finding(quote: str) -> dict[str, object]:
    return {
        "intervention": "drainage",
        "comparator": "no drainage",
        "outcome": "lymphocyst formation",
        "population": "",
        "direction": "no difference",
        "significant": False,
        "effect": "",
        "n": 234,
        "quote": quote,
    }


def test_prompt_carries_only_the_chunk_and_title() -> None:
    system, user = load_prompt()
    request = build_request(CHUNK, system, user)
    assert CHUNK.text in request.prompt and CHUNK.study_title in request.prompt
    assert (
        "{chunk_text}" not in request.prompt and "{study_title}" not in request.prompt
    )
    assert request.model == "claude-haiku-5-5"


def test_verbatim_quote_is_kept() -> None:
    quote = "No difference in the incidence of postoperative lymphocyst formation"
    result = parse_response(
        _response([_finding(quote)]), CHUNK, input_tokens=5, output_tokens=7
    )
    assert result.parse_ok and result.dropped_quotes == 0
    (finding,) = result.findings
    assert (
        finding.quote == quote and finding.finding_id == "s1:0#0" and finding.n == 234
    )
    assert result.mentions[1].kind == "other"
    assert result.triples[0].relation == "did not change"


def test_quote_differing_only_in_case_and_spacing_is_repaired_to_the_chunk_span() -> (
    None
):
    result = parse_response(
        _response([_finding("no  difference in the INCIDENCE")]), CHUNK, 0, 0
    )
    assert result.findings[0].quote == "No difference in the incidence"


def test_paraphrased_quote_is_dropped_and_counted() -> None:
    result = parse_response(
        _response([_finding("drains made no difference")]), CHUNK, 0, 0
    )
    assert result.findings == () and result.dropped_quotes == 1


def test_invalid_direction_is_dropped() -> None:
    bad = _finding("No difference") | {"direction": "sideways"}
    result = parse_response(_response([bad]), CHUNK, 0, 0)
    assert result.findings == () and result.dropped_quotes == 0 and result.parse_ok


def test_fenced_json_is_accepted_and_garbage_is_flagged() -> None:
    fenced = "```json\n" + _response([]) + "\n```"
    assert parse_response(fenced, CHUNK, 0, 0).parse_ok
    garbage = parse_response("sorry, I cannot", CHUNK, 0, 0)
    assert not garbage.parse_ok and garbage.findings == ()


def test_cost_uses_haiku_prices() -> None:
    assert (
        cost_usd(1_000_000, 1_000_000)
        == HAIKU_INPUT_USD_PER_MTOK + HAIKU_OUTPUT_USD_PER_MTOK
    )


class _EchoBackend:
    def complete(self, request: LLMRequest) -> LLMResponse:
        return LLMResponse(
            text=_response([_finding("lymphocyst formation")]),
            input_tokens=100,
            output_tokens=50,
        )


def test_extract_chunks_round_trips_through_jsonl(tmp_path: Path) -> None:
    llm = CachedLLM(tmp_path / "c.sqlite", _EchoBackend())
    extractions, failures = extract_chunks([CHUNK], llm, workers=2)
    assert failures == []
    path = tmp_path / "f.jsonl"
    write_extractions(path, extractions)
    assert read_extractions(path) == extractions


def test_extra_closing_brace_from_the_model_is_repaired() -> None:
    good = _response([])
    assert parse_response(good[:-3] + "}}]}", CHUNK, 0, 0).parse_ok
    assert parse_response(good[:-3] + "}}", CHUNK, 0, 0).parse_ok

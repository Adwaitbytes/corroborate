"""Records produced by fact extraction and shared by the graph arm and the HippoRAG 2 baseline."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal, cast

Direction = Literal["higher", "lower", "no difference", "unclear"]
DIRECTIONS: tuple[Direction, ...] = ("higher", "lower", "no difference", "unclear")
EntityKind = Literal["intervention", "outcome", "population", "condition", "other"]
ENTITY_KINDS: tuple[EntityKind, ...] = (
    "intervention",
    "outcome",
    "population",
    "condition",
    "other",
)

JsonObject = dict[str, object]


@dataclass(frozen=True)
class Finding:
    finding_id: str
    study_id: str
    chunk_id: str
    intervention: str
    comparator: str
    outcome: str
    population: str
    direction: Direction
    significant: bool | None
    effect: str
    n: int | None
    # Verbatim span of the chunk; extraction drops any finding whose quote is not in the chunk.
    quote: str


@dataclass(frozen=True)
class Mention:
    name: str
    kind: EntityKind


@dataclass(frozen=True)
class Triple:
    subject: str
    relation: str
    object: str


@dataclass(frozen=True)
class ChunkExtraction:
    chunk_id: str
    study_id: str
    findings: tuple[Finding, ...]
    mentions: tuple[Mention, ...]
    triples: tuple[Triple, ...]
    dropped_quotes: int
    parse_ok: bool
    input_tokens: int
    output_tokens: int


def _str(obj: JsonObject, key: str) -> str:
    value = obj.get(key)
    return value if isinstance(value, str) else ""


def _opt_int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _opt_bool(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def finding_from_json(obj: JsonObject) -> Finding:
    direction = _str(obj, "direction")
    if direction not in DIRECTIONS:
        raise ValueError(f"unknown direction {direction!r}")
    return Finding(
        finding_id=_str(obj, "finding_id"),
        study_id=_str(obj, "study_id"),
        chunk_id=_str(obj, "chunk_id"),
        intervention=_str(obj, "intervention"),
        comparator=_str(obj, "comparator"),
        outcome=_str(obj, "outcome"),
        population=_str(obj, "population"),
        direction=cast(Direction, direction),
        significant=_opt_bool(obj.get("significant")),
        effect=_str(obj, "effect"),
        n=_opt_int(obj.get("n")),
        quote=_str(obj, "quote"),
    )


def _objects(value: object) -> list[JsonObject]:
    if not isinstance(value, list):
        return []
    return [
        cast(JsonObject, item)
        for item in cast(list[object], value)
        if isinstance(item, dict)
    ]


def extraction_from_json(obj: JsonObject) -> ChunkExtraction:
    mentions: list[Mention] = []
    for item in _objects(obj.get("mentions")):
        kind = _str(item, "kind")
        mentions.append(
            Mention(
                _str(item, "name"),
                cast(EntityKind, kind if kind in ENTITY_KINDS else "other"),
            )
        )
    return ChunkExtraction(
        chunk_id=_str(obj, "chunk_id"),
        study_id=_str(obj, "study_id"),
        findings=tuple(finding_from_json(f) for f in _objects(obj.get("findings"))),
        mentions=tuple(mentions),
        triples=tuple(
            Triple(_str(t, "subject"), _str(t, "relation"), _str(t, "object"))
            for t in _objects(obj.get("triples"))
        ),
        dropped_quotes=_opt_int(obj.get("dropped_quotes")) or 0,
        parse_ok=obj.get("parse_ok") is True,
        input_tokens=_opt_int(obj.get("input_tokens")) or 0,
        output_tokens=_opt_int(obj.get("output_tokens")) or 0,
    )


def write_extractions(path: Path, extractions: list[ChunkExtraction]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for extraction in extractions:
            handle.write(
                json.dumps(asdict(extraction), ensure_ascii=False, sort_keys=True)
                + "\n"
            )


def read_extractions(path: Path) -> list[ChunkExtraction]:
    with path.open(encoding="utf-8") as handle:
        return [
            extraction_from_json(cast(JsonObject, json.loads(line)))
            for line in handle
            if line.strip()
        ]

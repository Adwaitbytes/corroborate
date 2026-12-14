import json
from dataclasses import asdict
from pathlib import Path

import pytest

from bench.analysis import (
    RequestLayout,
    TallyStudy,
    analysis_json,
    build_analysis,
    classify_error,
    confusion,
    index_reader_notes,
    notes_for,
    parse_reader_request,
    parse_tally,
    primary_notes,
    render_markdown,
    tally_label,
)
from bench.config import READER_PROMPT_PATH
from bench.dataset import Answer, MedEvidence, Question
from bench.llm_cache import LLMRequest
from bench.reader import ReaderPrompt, build_request
from bench.records import PredictionRecord
from bench.types import Evidence, Prediction, Retrieval
from tests.helpers import make_chunk, make_question, make_study

PROMPT = ReaderPrompt.load(READER_PROMPT_PATH)
LAYOUT = RequestLayout.from_prompt(PROMPT)
TALLY = (
    "Graph aggregate: 2 studies report findings on 'pain' for 'drug A' vs 'placebo': 1 lower (significant), 1 lower.",
    "  Study s1 (2004): lower, significant",
    "  Study s2 (2010): lower, not significant",
)


def _request(question: Question, notes: tuple[str, ...], run: int = 1) -> LLMRequest:
    retrieval = Retrieval(
        evidence=(Evidence(chunk=make_chunk("s1:0", "s1", 5, text="Pain fell."), score=1.0),),
        latency_ms=1.0,
        notes=notes,
    )
    return build_request(PROMPT, question, retrieval, run=run, model="m", max_tokens=10)


def _row(request: LLMRequest, label: str, rationale: str) -> tuple[str, str]:
    text = json.dumps({"label": label, "cited_study_ids": ["s1"], "rationale": rationale})
    response = {"text": text, "input_tokens": 1, "output_tokens": 1}
    return json.dumps(asdict(request)), json.dumps(response)


def test_reader_request_round_trips_question_run_and_notes() -> None:
    question = make_question()
    request = _request(question, TALLY, run=3)
    parsed = parse_reader_request(request.system, request.prompt, LAYOUT)
    assert parsed is not None
    assert parsed.run == 3
    assert parsed.question == question.question
    assert parsed.notes == TALLY


def test_reader_request_without_notes_and_non_reader_rows() -> None:
    request = _request(make_question(), ())
    parsed = parse_reader_request(request.system, request.prompt, LAYOUT)
    assert parsed is not None and parsed.notes == ()
    assert parse_reader_request("You extract findings.", "Title: x", LAYOUT) is None


def test_notes_are_joined_to_records_by_answer() -> None:
    question = make_question()
    rows = iter(
        [
            _row(_request(question, TALLY), "lower", "Both trials show less pain."),
            _row(_request(question, ()), "no difference", "No effect."),
        ]
    )
    index = index_reader_notes(rows, LAYOUT)
    hit = _record(
        question.question_id, "graph", 1, "lower", rationale="Both trials show less pain."
    )
    miss = _record(question.question_id, "graph", 1, "higher", rationale="Something else.")
    assert notes_for(hit, question, index) == TALLY
    assert notes_for(miss, question, index) is None


def test_tally_label_reads_significance_and_ties() -> None:
    studies = parse_tally(TALLY)
    assert studies is not None and len(studies) == 2
    assert tally_label(studies) == "tie"  # one significant lower, one non-significant
    assert parse_tally(("Abstention check: nothing matched.",)) is None
    assert tally_label([TallyStudy("s1", "2004", "higher", "significance not stated")]) == "higher"
    assert tally_label([TallyStudy("s1", "2004", "unclear", "significant")]) == "uncertain effect"
    assert tally_label([]) == "tie"


@pytest.mark.parametrize(
    ("gold", "predicted", "parse_ok", "expected"),
    [
        ("lower", "insufficient data", False, "parse failure"),
        ("lower", "insufficient data", True, "false abstention"),
        ("insufficient data", "lower", True, "missed abstention"),
        ("higher", "lower", True, "direction flip"),
        ("higher", "no difference", True, "missed effect"),
        ("uncertain effect", "lower", True, "spurious effect"),
        ("no difference", "uncertain effect", True, "no difference vs uncertain"),
    ],
)
def test_classify_error_rules(
    gold: Answer, predicted: Answer, parse_ok: bool, expected: str
) -> None:
    assert classify_error(gold, predicted, parse_ok) == expected


def test_classify_error_rejects_correct_predictions() -> None:
    with pytest.raises(ValueError):
        classify_error("lower", "lower", True)


GOLD: list[Answer] = ["lower", "higher", "no difference", "lower", "insufficient data", "lower"]
QUESTIONS = tuple(
    make_question(
        str(i),
        text=f"Is pain {i} higher, lower, or the same when comparing drug A to placebo?",
        answer=g,
        relevant=("s1", "s2") if i % 2 else ("s1",),
        review_id=f"r{i // 2}",
    )
    for i, g in enumerate(GOLD)
)


def _record(
    qid: str,
    arm: str,
    run: int,
    label: Answer,
    *,
    rationale: str = "",
    retrieved: tuple[str, ...] = ("s1", "s2"),
    cached: bool = False,
) -> PredictionRecord:
    prediction = Prediction(
        question_id=qid,
        arm=arm,
        run=run,
        label=label,
        cited_study_ids=("s1",),
        rationale=rationale or f"{arm} {qid} {run}",
        input_tokens=100,
        output_tokens=10,
        cost_usd=0.001,
        latency_ms=1500.0,
        parse_ok=True,
        retrieved_study_ids=retrieved,
    )
    return PredictionRecord(
        prediction=prediction,
        retrieval_latency_ms=500.0,
        reader_cached=cached,
        latency_source="live",
    )


def _arm(
    arm: str, wrong: set[int], *, retrieved: tuple[str, ...] = ("s1", "s2")
) -> dict[int, list[PredictionRecord]]:
    def label(i: int) -> Answer:
        gold = GOLD[i]
        return (
            ("insufficient data" if gold != "insufficient data" else "lower")
            if i in wrong
            else gold
        )

    return {
        run: [_record(str(i), arm, run, label(i), retrieved=retrieved) for i in range(len(GOLD))]
        for run in (1, 2)
    }


def test_build_analysis_end_to_end(tmp_path: Path) -> None:
    arm_runs = {
        "hydragraph": _arm("hydragraph", {0, 1}),
        "hybrid_rerank": _arm("hybrid_rerank", {2}, retrieved=("s1",)),
        "hydragraph_aggregation_off": _arm("hydragraph_aggregation_off", {5}),
        "oracle": _arm("oracle", set()),
        "closed_book": _arm("closed_book", {0, 1, 2, 3}, retrieved=()),
    }
    data = MedEvidence(
        questions=QUESTIONS,
        studies={
            "s1": make_study("s1", "Pain fell with drug A compared with placebo."),
            "s2": make_study("s2", "Pain did not change."),
        },
    )
    findings = tmp_path / "findings.jsonl"
    finding: dict[str, object] = {
        "study_id": "s1",
        "chunk_id": "s1:0",
        "direction": "lower",
        "significant": True,
        "quote": "pain FELL  with drug a",
    }
    rows: list[dict[str, object]] = [
        {
            "chunk_id": "s1:0",
            "parse_ok": True,
            "findings": [finding],
            "dropped_quotes": 1,
            "input_tokens": 1000,
            "output_tokens": 500,
        },
        {
            "chunk_id": "s2:0",
            "parse_ok": False,
            "findings": [],
            "dropped_quotes": 0,
            "input_tokens": 1000,
            "output_tokens": 0,
        },
    ]
    findings.write_text("".join(json.dumps(r) + "\n" for r in rows))
    questions = {q.question_id: q for q in QUESTIONS}
    tally_notes = {
        qid: (TALLY if qid in {"0", "3"} else ("Abstention check: none.",)) for qid in questions
    }

    analysis = build_analysis(arm_runs, data, tally_notes, findings_path=findings, resamples=200)

    assert analysis.headroom.best_baseline == "hybrid_rerank"
    assert analysis.confusion["hydragraph"]["lower"]["insufficient data"] == 1
    t = analysis.taxonomy
    assert (t.primary_wins, t.baseline_wins) == (1, 2)
    assert t.loser_errors["hybrid_rerank"]["false abstention"] == 2
    assert t.flags["hybrid_rerank"]["graph tally shown"] == 1
    assert t.flags["hydragraph"]["loser missing a relevant study"] == 0
    assert analysis.tally.with_tally == 2 and analysis.tally.with_abstention_note == 4
    assert analysis.tally.identical_without_tally is False  # question 1 differs without a tally
    e = analysis.extraction
    assert e is not None
    assert (e.findings, e.quotes_kept_verbatim_checked, e.chunks_parsed) == (1, 1, 1)
    ablation = {p.arm: p for p in analysis.ablations}["hydragraph_aggregation_off"]
    assert ablation.delta_run1 == pytest.approx(1 / 6)
    assert ablation.p_holm is not None
    variance = {v.arm: v for v in analysis.variance}["hydragraph"]
    assert variance.pairwise_label_agreement == pytest.approx(1.0)
    slices = {(s.dimension, s.value): s for s in analysis.slices}
    assert slices[("studies", "multi-study")].n == 3
    markdown = render_markdown(analysis)
    assert "## 7. Ablations against the full system" in markdown
    assert json.loads(analysis_json(analysis))["primary"] == "hydragraph"
    assert primary_notes(arm_runs, questions, {})["0"] is None


def test_confusion_counts_every_label() -> None:
    questions = {q.question_id: q for q in QUESTIONS}
    matrix = confusion(_arm("x", {0})[1], questions)
    assert sum(sum(row.values()) for row in matrix.values()) == len(GOLD)
    assert matrix["lower"]["insufficient data"] == 1

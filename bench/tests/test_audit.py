import json
from datetime import date

from bench.audit import (
    audit_provenance,
    audit_temporal,
    cutoffs_for,
    render_markdown,
    to_json,
)
from bench.dataset import Question
from bench.graph.model import ChunkExtraction, Finding
from tests.helpers import make_question, make_study

STUDIES = {
    "old": make_study(
        "old", "Drug A lowered pain versus placebo in this trial.", date="2001-05-10"
    ),
    "new": make_study("new", "Pain was lower with drug A than placebo.", date="2015-03-02"),
    "undated": make_study("undated", "Drug A had no effect on pain.", date=""),
}


def _finding(
    study_id: str, quote: str, *, outcome: str = "pain", comparator: str = "placebo"
) -> Finding:
    return Finding(
        finding_id=f"{study_id}:0#0",
        study_id=study_id,
        chunk_id=f"{study_id}:0",
        intervention="drug A",
        comparator=comparator,
        outcome=outcome,
        population="adults",
        direction="lower",
        significant=True,
        effect="",
        n=10,
        quote=quote,
    )


def _extraction(*findings: Finding) -> ChunkExtraction:
    first = findings[0]
    return ChunkExtraction(
        chunk_id=first.chunk_id,
        study_id=first.study_id,
        findings=findings,
        mentions=(),
        triples=(),
        dropped_quotes=0,
        parse_ok=True,
        input_tokens=0,
        output_tokens=0,
    )


def _questions() -> tuple[Question, ...]:
    return (make_question("q1"), make_question("q2"))


def test_cutoffs_cover_grid_and_each_date_boundary() -> None:
    grid = (date(2000, 1, 1),)
    cutoffs = cutoffs_for(grid, ("2001-05-10", "", "2001-05-10"))
    assert cutoffs == (date(2000, 1, 1), date(2001, 5, 9), date(2001, 5, 10))


def test_temporal_audit_counts_no_leaks_and_abstains_without_a_model_call() -> None:
    retrieved = {"q1": ("old", "new", "undated"), "q2": ("new",)}
    audit = audit_temporal(_questions(), retrieved, STUDIES, (date(2000, 1, 1), date(2010, 1, 1)))
    assert audit.leaks == 0
    assert audit.wrongly_dropped == 0
    assert audit.abstention_mismatches == 0
    assert audit.unresolved_study_ids == 0
    assert audit.undated_retrieved == 1
    assert audit.undated_returned_with_as_of == 0
    # q1: 2000, 2010 grid + 2001-05-09/10 + 2015-03-01/02 -> 6 cutoffs; q2: 2000, 2010, 2015-03-01/02 -> 4.
    assert audit.checks == 10
    # q1 abstains at 2000-01-01 and 2001-05-09; q2 abstains at 2000, 2010 and 2015-03-01.
    assert audit.abstentions == 5
    assert audit.abstentions_without_model_call == 5
    assert audit.reader_calls == 5
    # Without as_of the undated study is kept, so it is only ever hidden by a date filter.
    assert audit.undated_returned_without_as_of == 1


def test_temporal_audit_flags_an_unknown_study_id() -> None:
    audit = audit_temporal(_questions(), {"q1": ("ghost",), "q2": ("new",)}, STUDIES, ())
    assert audit.unresolved_study_ids == 1


def test_provenance_accepts_case_and_whitespace_drift_only() -> None:
    ok = _finding("old", "drug a  LOWERED pain")
    bad = _finding("new", "Pain rose with drug A")
    audit = audit_provenance(STUDIES, [_extraction(ok), _extraction(bad)])
    assert audit.findings == 2
    assert audit.verbatim_exact == 0
    assert audit.verbatim_case_whitespace == 1
    assert audit.not_verbatim == ("new:0#0",)


def test_provenance_resolves_studies_chunks_and_graph_edges() -> None:
    good = _finding("old", "Drug A lowered pain")
    orphan = _finding("missing", "anything")
    no_comparator = _finding("new", "Pain was lower", comparator="")
    no_outcome = _finding("new", "drug A than placebo", outcome="")
    audit = audit_provenance(
        STUDIES, [_extraction(good), _extraction(orphan), _extraction(no_comparator, no_outcome)]
    )
    assert audit.unknown_study == ("missing:0#0",)
    assert audit.unknown_chunk == ("missing:0#0",)
    assert audit.findings_in_graph == 3
    assert audit.findings_without_outcome == 1
    # old: REPORTS, INTERVENTION, COMPARED_WITH, ON; new: REPORTS, INTERVENTION, ON.
    assert audit.graph_edges == 7
    assert audit.unresolved_edges == 0
    assert audit.edges_skipped_empty_name == 1


def test_outputs_are_deterministic_and_labelled_post_hoc() -> None:
    temporal = audit_temporal(_questions(), {"q1": ("old",), "q2": ("new",)}, STUDIES, ())
    provenance = audit_provenance(STUDIES, [_extraction(_finding("old", "Drug A lowered"))])
    first = to_json(temporal, provenance)
    assert first == to_json(temporal, provenance)
    payload = json.loads(first)
    assert payload["label"] == "post-hoc audit, descriptive"
    assert payload["passed"] is True
    markdown = render_markdown(temporal, provenance)
    assert "post-hoc audit, descriptive" in markdown
    assert "| leaks | 0 |" in markdown

from datetime import date

from corroborate_api.core import (
    ClaimChecker,
    PathNode,
    claim_to_question,
    effect_of,
    parse_path,
    pick_quote,
)
from tests.fakes import FakeReader, FakeRetriever, sample_evidence

CLAIM = "Is lymphocyst formation lower with retroperitoneal drainage vs no drainage?"


def test_parse_path_keeps_unknown_elements_as_generic_nodes() -> None:
    nodes = parse_path(("intervention: drain", "comparator:none", "weird", "", "Finding:Lower"))
    assert nodes == (
        PathNode("intervention", "drain"),
        PathNode("comparator", "none"),
        PathNode("node", "weird"),
        PathNode("finding", "Lower"),
    )


def test_effect_prefers_longest_label() -> None:
    assert effect_of((PathNode("finding", "no difference (p=0.4)"),)) == "no difference"
    assert effect_of((PathNode("finding", "higher"),)) == "higher"
    assert effect_of((PathNode("outcome", "higher"),)) is None


def test_pick_quote_is_verbatim_and_prefers_matching_sentence() -> None:
    text = "Background text here. Lymphocyst formation was 9% with drainage. Funding: none."
    quote = pick_quote(CLAIM, [text])
    assert quote == "Lymphocyst formation was 9% with drainage."
    assert quote in text


def test_pick_quote_truncates_long_sentences_with_ellipsis() -> None:
    quote = pick_quote("drainage", ["drainage " * 200])
    assert len(quote) <= 481
    assert quote.endswith("…")


def test_claim_question_ids_are_stable() -> None:
    assert claim_to_question(CLAIM).question_id == claim_to_question(CLAIM).question_id
    assert claim_to_question(CLAIM).question == CLAIM


def test_check_groups_studies_sorts_by_date_and_tallies() -> None:
    reader = FakeReader(label="lower", cost_usd=0.02)
    result = ClaimChecker(FakeRetriever(sample_evidence()), reader).check(CLAIM, None)
    assert result.verdict == "lower"
    assert not result.abstained
    assert [s.study_id for s in result.studies] == ["S1", "S2"]
    assert result.studies[0].effect == "lower"
    assert result.studies[1].effect == "no difference"
    assert result.studies[0].path[0] == PathNode("intervention", "retroperitoneal drainage")
    assert result.tally.studies == 2
    assert result.tally.cited == 2
    assert result.tally.by_effect["lower"] == 1
    assert result.tally.by_effect["no difference"] == 1
    assert result.tally.unreported == 0
    assert result.cost_usd == 0.02
    assert result.notes == ("2 studies aggregated",)


def test_as_of_drops_later_studies_before_reading() -> None:
    reader = FakeReader()
    result = ClaimChecker(FakeRetriever(sample_evidence()), reader).check(CLAIM, date(2005, 1, 1))
    assert [s.study_id for s in result.studies] == ["S1"]
    assert {e.chunk.study_id for e in reader.seen[0].evidence} == {"S1"}


def test_abstains_without_calling_reader_when_nothing_survives_as_of() -> None:
    reader = FakeReader()
    result = ClaimChecker(FakeRetriever(sample_evidence()), reader).check(CLAIM, date(1990, 1, 1))
    assert result.abstained
    assert result.verdict == "insufficient data"
    assert result.abstain_reason is not None and "1990-01-01" in result.abstain_reason
    assert reader.seen == []
    assert result.cost_usd == 0.0


def test_reader_insufficient_data_is_an_abstention() -> None:
    result = ClaimChecker(
        FakeRetriever(sample_evidence()), FakeReader(label="insufficient data")
    ).check(CLAIM, None)
    assert result.abstained
    assert len(result.studies) == 2


def test_parse_path_drops_known_kinds_with_empty_labels() -> None:
    nodes = parse_path(("intervention:drain", "comparator:", "comparator:  ", "study:1 (2007)"))
    assert [(n.kind, n.label) for n in nodes] == [("intervention", "drain"), ("study", "1 (2007)")]

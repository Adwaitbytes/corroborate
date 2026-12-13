from bench.packing import pack_greedy
from tests.helpers import make_chunk


def test_packs_in_rank_order_until_budget() -> None:
    ranked = [(make_chunk("a:0", "a", 300), 3.0), (make_chunk("b:0", "b", 300), 2.0)]
    packed = pack_greedy(ranked, budget_tokens=500)
    assert [e.chunk.chunk_id for e in packed] == ["a:0"]
    assert packed[0].score == 3.0


def test_skips_chunk_that_does_not_fit_but_keeps_smaller_later_ones() -> None:
    ranked = [
        (make_chunk("a:0", "a", 300), 3.0),
        (make_chunk("b:0", "b", 400), 2.0),
        (make_chunk("c:0", "c", 150), 1.0),
    ]
    packed = pack_greedy(ranked, budget_tokens=500)
    assert [e.chunk.chunk_id for e in packed] == ["a:0", "c:0"]
    assert sum(e.chunk.n_tokens for e in packed) <= 500


def test_duplicate_chunks_are_packed_once() -> None:
    chunk = make_chunk("a:0", "a", 10)
    packed = pack_greedy([(chunk, 2.0), (chunk, 1.0)], budget_tokens=100)
    assert len(packed) == 1


def test_zero_budget_packs_nothing() -> None:
    assert pack_greedy([(make_chunk("a:0", "a", 10), 1.0)], budget_tokens=0) == ()

from bench.corpus import build_corpus
from tests.helpers import make_study


def test_corpus_orders_chunks_by_study_then_position() -> None:
    studies = {
        "b": make_study("b", "beta " * 10),
        "a": make_study("a", "alpha " * 900),
    }
    corpus = build_corpus(studies)
    assert [c.chunk_id for c in corpus.chunks] == ["a:0", "a:1", "a:2", "b:0"]
    assert [c.chunk_id for c in corpus.chunks_of("a")] == ["a:0", "a:1", "a:2"]
    assert corpus.chunks_of("missing") == ()

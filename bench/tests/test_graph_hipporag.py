import numpy as np
import scipy.sparse as sp
from graph_fakes import BagOfWords

from bench.dataset import Question
from bench.graph.hipporag import HippoRAG2Retriever, personalized_pagerank
from bench.graph.model import ChunkExtraction, Triple
from bench.types import Chunk


def _chunk(cid: str, text: str) -> Chunk:
    return Chunk(cid, cid.split(":")[0], "t", "2000-01-01", text, len(text.split()))


CHUNKS = {
    "1:0": _chunk("1:0", "aspirin lowered stroke risk in elderly patients"),
    "2:0": _chunk(
        "2:0", "drainage did not change lymphocyst formation after hysterectomy"
    ),
    "3:0": _chunk("3:0", "statins reduced cholesterol levels"),
}
EXTRACTIONS = [
    ChunkExtraction(
        "1:0",
        "1",
        (),
        (),
        (Triple("aspirin", "lowered", "stroke risk"),),
        0,
        True,
        0,
        0,
    ),
    ChunkExtraction(
        "2:0",
        "2",
        (),
        (),
        (Triple("drainage", "did not change", "lymphocyst formation"),),
        0,
        True,
        0,
        0,
    ),
    ChunkExtraction(
        "3:0",
        "3",
        (),
        (),
        (Triple("statins", "reduced", "cholesterol"),),
        0,
        True,
        0,
        0,
    ),
]


def test_ppr_is_a_distribution_concentrated_near_the_seed() -> None:
    m = sp.csr_matrix(np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]], dtype=float))
    scores = personalized_pagerank(m, np.array([1.0, 0.0, 0.0]), damping=0.5)
    assert abs(scores.sum() - 1.0) < 1e-6
    assert scores[0] > scores[1] > scores[2]


def test_linked_triples_pull_their_passage_to_the_top() -> None:
    retriever = HippoRAG2Retriever(CHUNKS, EXTRACTIONS, BagOfWords())
    q = Question(
        "q",
        "Is lymphocyst formation higher when comparing drainage to none?",
        "lower",
        ("2",),
        "r",
        1,
        "",
        False,
        "",
    )
    result = retriever.retrieve(q, 6000)
    assert result.evidence[0].chunk.chunk_id == "2:0"
    assert len(result.evidence) == 3


def test_budget_limits_passages() -> None:
    retriever = HippoRAG2Retriever(CHUNKS, EXTRACTIONS, BagOfWords())
    q = Question("q", "aspirin stroke", "lower", ("1",), "r", 1, "", False, "")
    result = retriever.retrieve(q, 8)
    assert sum(e.chunk.n_tokens for e in result.evidence) <= 8

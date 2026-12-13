"""HippoRAG 2 retrieval (arm 6), reimplemented from the paper over our shared extracted triples.

The `hipporag` package pins vLLM and an OpenAI client and does not install on macOS / Python 3.12, so this
follows Gutierrez et al. 2025 ("From RAG to Memory", HippoRAG 2) and its reference code:

* Offline: phrase nodes are triple subjects and objects; relation edges join a triple's subject and object;
  synonym edges join phrases whose embeddings reach cosine 0.8; context edges join each passage to the phrases
  extracted from it. The triples are the same ones arm 7 extracted (bench.graph.extract), not a second pass.
* Online: query-to-triple linking ranks triples by embedding similarity and keeps the top 5. Each phrase of a
  kept triple gets the triple's score divided by the number of passages containing the phrase; every passage
  gets its dense query similarity (min-max scaled) times the passage node weight 0.05. Personalized PageRank
  with damping 0.5 from that reset vector ranks passages.
* Deviation: the paper filters linked triples with an LLM ("recognition memory"). We skip it so no arm but
  the reader calls an LLM at query time; with no triple linked, ranking falls back to dense passage scores.
"""

import time
from collections import defaultdict
from collections.abc import Mapping

import numpy as np
import scipy.sparse as sp

from bench.dataset import Question
from bench.graph.build import normalize_name
from bench.graph.embed import Embedder, Matrix
from bench.graph.model import ChunkExtraction
from bench.types import Chunk, Evidence, Retrieval

DAMPING = 0.5
PASSAGE_NODE_WEIGHT = 0.05
SYNONYM_THRESHOLD = 0.8
SYNONYM_TOP_K = 100
LINKED_TRIPLES = 5
QUERY_INSTRUCTION = "Instruct: Given a clinical question, retrieve passages and facts that answer it\nQuery:"


def _top_neighbors(
    vectors: Matrix, threshold: float, top_k: int, block: int = 2048
) -> list[tuple[int, int, float]]:
    """Blockwise k-NN so tens of thousands of phrases never need a full similarity matrix in memory."""
    edges: list[tuple[int, int, float]] = []
    for start in range(0, len(vectors), block):
        sims = vectors[start : start + block] @ vectors.T
        for row in range(sims.shape[0]):
            i = start + row
            sims[row, i] = -1.0
            candidates = np.argpartition(-sims[row], min(top_k, len(vectors) - 1))[
                :top_k
            ]
            for j in candidates:
                score = float(sims[row, j])
                if score >= threshold and i < int(j):
                    edges.append((i, int(j), score))
    return edges


def personalized_pagerank(
    matrix: sp.csr_matrix,
    reset: np.ndarray,
    *,
    damping: float,
    iterations: int = 100,
    tol: float = 1e-8,
) -> np.ndarray:
    """Power iteration on the column-stochastic walk; dangling nodes return their mass to the reset vector."""
    out_degree = np.asarray(matrix.sum(axis=1)).ravel()
    inv = np.divide(
        1.0, out_degree, out=np.zeros_like(out_degree), where=out_degree > 0
    )
    walk = sp.csr_matrix(matrix.multiply(inv[:, None]).transpose())
    reset = reset / reset.sum()
    dangling = out_degree == 0
    scores = reset.copy()
    for _ in range(iterations):
        spread = walk @ scores + scores[dangling].sum() * reset
        updated = (1 - damping) * reset + damping * spread
        if np.abs(updated - scores).sum() < tol:
            return updated
        scores = updated
    return scores


class HippoRAG2Retriever:
    name = "hipporag2"

    def __init__(
        self,
        chunks: Mapping[str, Chunk],
        extractions: list[ChunkExtraction],
        embedder: Embedder,
    ) -> None:
        self._embedder = embedder
        self._chunk_ids = sorted(chunks)
        self._chunks = chunks
        phrase_index: dict[str, int] = {}
        triples: list[tuple[int, int, str]] = []
        phrase_passages: dict[int, set[int]] = defaultdict(set)
        passage_of = {cid: i for i, cid in enumerate(self._chunk_ids)}
        for extraction in extractions:
            passage = passage_of.get(extraction.chunk_id)
            if passage is None:
                continue
            for triple in extraction.triples:
                ends = [normalize_name(triple.subject), normalize_name(triple.object)]
                if not all(ends):
                    continue
                ids = [phrase_index.setdefault(e, len(phrase_index)) for e in ends]
                triples.append(
                    (
                        ids[0],
                        ids[1],
                        f"{triple.subject} {triple.relation} {triple.object}",
                    )
                )
                for node in ids:
                    phrase_passages[node].add(passage)
        self._phrases = sorted(phrase_index, key=phrase_index.__getitem__)
        self._triples = triples
        self._phrase_passages = phrase_passages
        n_phrase, n_passage = len(self._phrases), len(self._chunk_ids)
        self._n_phrase = n_phrase
        rows: list[int] = []
        cols: list[int] = []
        weights: list[float] = []

        def edge(a: int, b: int, w: float) -> None:
            rows.extend((a, b))
            cols.extend((b, a))
            weights.extend((w, w))

        for subject, obj, _ in triples:
            if subject != obj:
                edge(subject, obj, 1.0)
        phrase_vectors = (
            embedder.encode(self._phrases)
            if self._phrases
            else np.zeros((0, 1), np.float32)
        )
        for a, b, score in _top_neighbors(
            phrase_vectors, SYNONYM_THRESHOLD, SYNONYM_TOP_K
        ):
            edge(a, b, score)
        for phrase, passages in phrase_passages.items():
            for passage in passages:
                edge(phrase, n_phrase + passage, 1.0)
        size = n_phrase + n_passage
        self._size = size
        self._matrix = sp.csr_matrix((weights, (rows, cols)), shape=(size, size))
        self._passage_vectors = embedder.encode(
            [chunks[c].text for c in self._chunk_ids]
        )
        self._triple_vectors = (
            embedder.encode([t for _, _, t in triples])
            if triples
            else np.zeros((0, 1), np.float32)
        )

    def ranked_chunk_ids(self, query: str) -> list[str]:
        q = self._embedder.encode([QUERY_INSTRUCTION + query])[0]
        dense = self._passage_vectors @ q
        lo, hi = float(dense.min()), float(dense.max())
        dense_scaled = (dense - lo) / (hi - lo) if hi > lo else np.ones_like(dense)
        if not self._triples:
            return [self._chunk_ids[i] for i in np.argsort(-dense)]
        triple_scores = self._triple_vectors @ q
        top = np.argsort(-triple_scores)[:LINKED_TRIPLES]
        reset = np.zeros(self._size, dtype=np.float64)
        for t in top:
            subject, obj, _ = self._triples[int(t)]
            for phrase in (subject, obj):
                specificity = max(len(self._phrase_passages[phrase]), 1)
                reset[phrase] += float(triple_scores[t]) / specificity
        reset[self._n_phrase :] = dense_scaled * PASSAGE_NODE_WEIGHT
        if reset.sum() <= 0:
            return [self._chunk_ids[i] for i in np.argsort(-dense)]
        scores = personalized_pagerank(self._matrix, reset, damping=DAMPING)[
            self._n_phrase :
        ]
        return [self._chunk_ids[i] for i in np.argsort(-scores)]

    def retrieve(self, question: Question, budget_tokens: int) -> Retrieval:
        started = time.perf_counter()
        evidence: list[Evidence] = []
        used = 0
        for rank, chunk_id in enumerate(self.ranked_chunk_ids(question.question)):
            chunk = self._chunks[chunk_id]
            if used + chunk.n_tokens > budget_tokens:
                if budget_tokens - used < 50:
                    break
                continue
            evidence.append(Evidence(chunk=chunk, score=1.0 / (rank + 1)))
            used += chunk.n_tokens
        return Retrieval(
            evidence=tuple(evidence), latency_ms=(time.perf_counter() - started) * 1000
        )

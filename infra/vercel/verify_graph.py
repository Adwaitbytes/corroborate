"""Build-time check that the loaded graph survived a graph-node restart.

Every study must be present as a source holding all of its relations; otherwise the image build fails
instead of shipping an empty or partial graph.
"""

import sys

from bench.graph.embed import CachedEmbedder
from bench.graph.load import EMBED_CACHE, build_facts, corpus
from bench.graph.store import open_graph


def main() -> int:
    data, _ = corpus()
    embedder = CachedEmbedder(EMBED_CACHE)
    facts = build_facts(data, embedder)
    embedder.release()
    graph = open_graph("hydradb")
    incomplete: list[str] = []
    try:
        for study_id in sorted(facts.studies):
            stored = graph.sources.get(f"study:{study_id}")
            expected = len(facts.study_facts(study_id)["relations"])
            if stored is None or stored.relations < expected:
                incomplete.append(study_id)
    finally:
        graph.close()
    if incomplete:
        print(
            f"{len(incomplete)} of {len(facts.studies)} studies incomplete after restart, "
            f"e.g. {incomplete[:5]}",
            file=sys.stderr,
        )
        return 1
    print(f"verified {len(facts.studies)} studies after restart", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

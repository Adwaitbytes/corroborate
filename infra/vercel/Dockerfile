# Corroborate API and HydraDB in one image, for a Vercel Function on the Container Runtime.
# infra/vercel/deploy.py stages the build context (repository layout, this file as Dockerfile.vercel)
# and deploys it; Vercel builds the image remotely. See infra/vercel/DECISION.md.
#
# Unlike the Hugging Face Space, the evidence graph is loaded while the image builds and the SlateDB
# directory ships inside the image, so a cold start only boots graph-node and the API.
# Every stage starts from the HydraDB image: graph-node links against Ubuntu 24.04's libgraphblas and
# glibc, and the Python venv must see the same paths everywhere.
FROM ghcr.io/hydra-db/hydradb:0.5.0 AS base
# graph-node configuration, identical when the graph is built and when it is served, so the runtime
# opens exactly the namespace the build wrote. Bolt, admin and HTTP stay on loopback.
ENV CLOUD_PROVIDER=local \
    LOCAL_PATH=/srv/hydradb/data \
    GRAPH_AUTH_TOKEN_FILE=/srv/hydradb/run/auth-token \
    GRAPH_NAMESPACE=default \
    GRAPH_ID=default \
    GRAPH_CELL_ID=cell-0 \
    GRAPH_CELLS=cell-0 \
    GRAPH_NODE_ID=node-0 \
    GRAPH_BOLT_ADDR=127.0.0.1:7687 \
    GRAPH_ADMIN_ADDR=127.0.0.1:9090 \
    GRAPH_HTTP_ADDR=127.0.0.1:8443 \
    GRAPH_ADVERTISED_BOLT_ADDR=127.0.0.1:7687 \
    GRAPH_BOLT_NODE_ADDRESSES=node-0=127.0.0.1:7687 \
    GRAPH_ALLOW_PLAINTEXT=true \
    GRAPH_USAGE_REPORT_ENABLED=false \
    HYDRADB_URL=bolt://127.0.0.1:7687 \
    HF_HOME=/srv/hf

FROM base AS build
USER root
COPY --from=ghcr.io/astral-sh/uv:0.12.18 /uv /usr/local/bin/uv
# git: bench depends on selfgraph from a pinned GitHub commit.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git \
    && rm -rf /var/lib/apt/lists/*

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_INSTALL_DIR=/srv/python \
    UV_PYTHON_PREFERENCE=only-managed
WORKDIR /srv
RUN uv python install 3.12

# Third-party dependencies only. bench and the API run from source on PYTHONPATH, so editing them
# reuses this layer, the model and the baked graph instead of rebuilding everything.
COPY bench/pyproject.toml bench/README.md bench/
COPY app/api/pyproject.toml app/api/uv.lock app/api/
RUN cd app/api \
    && uv sync --frozen --no-dev --python 3.12 --no-install-project --no-install-package bench
ENV PATH="/srv/app/api/.venv/bin:$PATH"

# The query embedder runs on CPU from a baked-in copy, so the service never downloads at runtime.
ARG EMBED_MODEL=Qwen/Qwen3-Embedding-0.6B
RUN python -c "from huggingface_hub import snapshot_download; snapshot_download('${EMBED_MODEL}')"

FROM build AS graph
COPY bench/src/ /srv/bench/src/
ENV PYTHONPATH=/srv/bench/src:/srv/app/api/src \
    CORROBORATE_GRAPH_SNAPSHOT=/srv/snapshot/graph-startup.npz
# MedEvidence at the preregistered revision; the build fails if the bytes differ.
ARG MEDEVIDENCE_SHA256=14d6d784d6b7bb9ddfc13fded85d09be6b7e029007e648285e9ead8ea647b705
COPY data/raw/medEvidence.csv /srv/data/raw/medEvidence.csv
RUN echo "${MEDEVIDENCE_SHA256}  /srv/data/raw/medEvidence.csv" | sha256sum -c -
COPY results/graph/ /srv/results/graph/
COPY cache/embeddings/ /srv/bench/.cache/embeddings/
# Only the snapshot writer, so other API edits leave the graph layer cached.
COPY app/api/src/corroborate_api/__init__.py app/api/src/corroborate_api/graph_snapshot.py \
    /srv/app/api/src/corroborate_api/
COPY build-graph.sh verify_graph.py /srv/build/
ENV OMP_NUM_THREADS=2 HF_HUB_OFFLINE=1
RUN bash /srv/build/build-graph.sh

FROM base AS runtime
USER root
# The function runs as uid 1000 (the image's "ubuntu" user); it owns everything the processes write:
# graph-node's data and cache dirs, the bench caches.
RUN mkdir -p /srv/hydradb/run \
    && chown -R 1000:1000 /srv /var/cache/slatedb /tmp/graph
WORKDIR /srv
COPY --from=build --chown=1000:1000 /srv/python /srv/python
COPY --from=build --chown=1000:1000 /srv/app/api/.venv /srv/app/api/.venv
COPY --from=build --chown=1000:1000 /srv/hf /srv/hf
COPY --from=graph --chown=1000:1000 /srv/data /srv/data
COPY --from=graph --chown=1000:1000 /srv/hydradb/data /srv/hydradb/data
COPY --from=graph --chown=1000:1000 /srv/snapshot /srv/snapshot

# Embedding cache and a consistent backup of the benchmark LLM cache, so benchmark questions replay
# without model calls.
COPY --chown=1000:1000 cache/ /srv/bench/.cache/
# Tuned thresholds and the scored run that /api/parity compares against.
COPY --chown=1000:1000 results/ /srv/results/
COPY --chown=1000:1000 bench/src/ /srv/bench/src/
COPY --chown=1000:1000 bench/prompts/ /srv/bench/prompts/
COPY --chown=1000:1000 app/api/src/ /srv/app/api/src/
COPY --chmod=0755 entrypoint.sh /usr/local/bin/corroborate-entrypoint

ENV PATH="/srv/app/api/.venv/bin:$PATH" \
    PYTHONPATH=/srv/bench/src:/srv/app/api/src \
    PYTHONUNBUFFERED=1 \
    RUST_LOG=error \
    HF_HUB_OFFLINE=1 \
    OMP_NUM_THREADS=2 \
    TOKENIZERS_PARALLELISM=false \
    HOST=0.0.0.0 \
    PORT=8080 \
    CORROBORATE_TRUST_PROXY=1 \
    CORROBORATE_RETRIEVER=corroborate_api.graph_snapshot:build_retriever \
    CORROBORATE_GRAPH_SNAPSHOT=/srv/snapshot/graph-startup.npz \
    CORROBORATE_DATASET=/srv/data/raw/medEvidence.csv \
    CORROBORATE_PARITY_BASELINE=/srv/results/hydragraph/run1.jsonl \
    MEDEVIDENCE_CSV=/srv/data/raw/medEvidence.csv

USER 1000
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/corroborate-entrypoint"]

# Corroborate API and HydraDB in one container, for a Hugging Face Docker Space (cpu-basic, port 7860).
# infra/hf-space/deploy.py stages the build context with the repository layout under /srv, because
# bench resolves its data, results and caches relative to its own source tree.
# Both stages start from the HydraDB image: graph-node links against Ubuntu 24.04's libgraphblas
# and glibc, and the Python venv must see the same paths in both stages.
FROM ghcr.io/hydra-db/hydradb:0.5.0 AS build
USER root
COPY --from=ghcr.io/astral-sh/uv:0.12.18 /uv /usr/local/bin/uv
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_INSTALL_DIR=/srv/python \
    UV_PYTHON_PREFERENCE=only-managed HF_HOME=/srv/hf
WORKDIR /srv
RUN uv python install 3.12

COPY bench/pyproject.toml bench/README.md bench/
COPY bench/src/ bench/src/
COPY bench/prompts/ bench/prompts/
COPY app/api/pyproject.toml app/api/uv.lock app/api/
COPY app/api/src/ app/api/src/
RUN cd app/api && uv sync --frozen --no-dev --python 3.12

# The query embedder runs on CPU from a baked-in copy, so the service never downloads at runtime.
ARG EMBED_MODEL=Qwen/Qwen3-Embedding-0.6B
RUN /srv/app/api/.venv/bin/python -c \
    "from huggingface_hub import snapshot_download; snapshot_download('${EMBED_MODEL}')"

FROM ghcr.io/hydra-db/hydradb:0.5.0 AS runtime
USER root
# Spaces run the container as uid 1000 (the image's "ubuntu" user), so everything the processes
# write is owned by it: graph-node's data and cache dirs, the bench caches and results.
RUN mkdir -p /srv/hydradb/data /srv/hydradb/run \
    && chown -R 1000:1000 /srv /var/cache/slatedb /tmp/graph
WORKDIR /srv
COPY --from=build --chown=1000:1000 /srv/python /srv/python
COPY --from=build --chown=1000:1000 /srv/app/api /srv/app/api
COPY --from=build --chown=1000:1000 /srv/bench /srv/bench
COPY --from=build --chown=1000:1000 /srv/hf /srv/hf

# MedEvidence at the preregistered revision; the build fails if the bytes differ.
ARG MEDEVIDENCE_SHA256=14d6d784d6b7bb9ddfc13fded85d09be6b7e029007e648285e9ead8ea647b705
COPY --chown=1000:1000 data/raw/medEvidence.csv /srv/data/raw/medEvidence.csv
RUN echo "${MEDEVIDENCE_SHA256}  /srv/data/raw/medEvidence.csv" | sha256sum -c -

# Extracted facts, tuned thresholds and the scored run that /api/parity compares against.
COPY --chown=1000:1000 results/ /srv/results/
# Embedding caches and a consistent backup of the benchmark LLM cache, so benchmark questions
# replay without model calls.
COPY --chown=1000:1000 bench/.cache/ /srv/bench/.cache/
COPY --chmod=0755 entrypoint.sh /usr/local/bin/corroborate-entrypoint
COPY --chmod=0644 loading.py /srv/loading.py

ENV PATH="/srv/app/api/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/srv/hf \
    HF_HUB_OFFLINE=1 \
    OMP_NUM_THREADS=2 \
    HOST=0.0.0.0 \
    PORT=7860 \
    CORROBORATE_TRUST_PROXY=1 \
    CORROBORATE_DATASET=/srv/data/raw/medEvidence.csv \
    CORROBORATE_PARITY_BASELINE=/srv/results/hydragraph/run1.jsonl \
    MEDEVIDENCE_CSV=/srv/data/raw/medEvidence.csv \
    HYDRADB_URL=bolt://127.0.0.1:7687 \
    CLOUD_PROVIDER=local \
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
    GRAPH_USAGE_REPORT_ENABLED=false

USER 1000
EXPOSE 7860
ENTRYPOINT ["/usr/local/bin/corroborate-entrypoint"]

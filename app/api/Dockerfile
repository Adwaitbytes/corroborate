# Corroborate API. Build from the repository root so the bench package is in context:
#   docker build -f app/api/Dockerfile -t corroborate-api .
# The image mirrors the repository layout under /srv, because bench resolves its data, results and
# caches relative to its own source tree (bench/src/bench/config.py, bench/src/bench/graph/paths.py).
FROM python:3.12-slim-bookworm AS build
COPY --from=ghcr.io/astral-sh/uv:0.12.18 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never HF_HOME=/srv/hf
WORKDIR /srv

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates git \
    && rm -rf /var/lib/apt/lists/*

# MedEvidence at the preregistered revision; the build fails if the bytes differ.
ARG MEDEVIDENCE_REVISION=844757da1b09818b84fed23207c6764fbb08cc11
ARG MEDEVIDENCE_SHA256=14d6d784d6b7bb9ddfc13fded85d09be6b7e029007e648285e9ead8ea647b705
RUN mkdir -p data/raw \
    && curl -fsSL -o data/raw/medEvidence.csv \
       "https://huggingface.co/datasets/clcp/med-evidence/resolve/${MEDEVIDENCE_REVISION}/medEvidence.csv" \
    && echo "${MEDEVIDENCE_SHA256}  data/raw/medEvidence.csv" | sha256sum -c -

# Both packages install editable, so bench finds /srv/data, /srv/results and /srv/bench/.cache.
COPY bench/pyproject.toml bench/README.md bench/
COPY bench/src/ bench/src/
COPY bench/prompts/ bench/prompts/
COPY app/api/pyproject.toml app/api/uv.lock app/api/
COPY app/api/src/ app/api/src/
RUN cd app/api && uv sync --frozen --no-dev

# The query embedder runs on CPU from a baked-in copy, so the service never downloads at runtime.
ARG EMBED_MODEL=Qwen/Qwen3-Embedding-0.6B
RUN /srv/app/api/.venv/bin/python -c \
    "from huggingface_hub import snapshot_download; snapshot_download('${EMBED_MODEL}')"

FROM python:3.12-slim-bookworm AS runtime

RUN groupadd --system app && useradd --system --gid app --home /srv app
WORKDIR /srv
COPY --from=build --chown=app:app /srv/app/api /srv/app/api
COPY --from=build --chown=app:app /srv/bench /srv/bench
COPY --from=build --chown=app:app /srv/data /srv/data
COPY --from=build --chown=app:app /srv/hf /srv/hf
# Extracted facts and tuned thresholds the graph retriever reads at start-up.
COPY --chown=app:app results/graph/findings.jsonl /srv/results/graph/findings.jsonl
COPY --chown=app:app results/tuning/ /srv/results/tuning/
# Staged by infra/deploy.md: the embedding cache, the benchmark LLM cache (so benchmark questions
# replay offline) and results/hydragraph/run1.jsonl for /api/parity. Laid out like the repository.
COPY --chown=app:app app/api/deploy-assets/ /srv/
RUN mkdir -p /srv/bench/.cache && chown app:app /srv/bench/.cache

ENV PATH="/srv/app/api/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/srv/hf \
    HF_HUB_OFFLINE=1 \
    OMP_NUM_THREADS=2 \
    HOST=0.0.0.0 \
    PORT=8000 \
    CORROBORATE_TRUST_PROXY=1 \
    CORROBORATE_DATASET=/srv/data/raw/medEvidence.csv \
    CORROBORATE_PARITY_BASELINE=/srv/results/hydragraph/run1.jsonl

USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status == 200 else 1)"
CMD ["python", "-m", "corroborate_api"]

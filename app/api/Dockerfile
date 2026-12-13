# Corroborate API. Build from the repository root so the bench package is in context:
#   docker build -f app/api/Dockerfile -t corroborate-api .
FROM python:3.12-slim-bookworm AS build
COPY --from=ghcr.io/astral-sh/uv:0.12.18 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /srv

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# MedEvidence at the preregistered revision; the build fails if the bytes differ.
ARG MEDEVIDENCE_REVISION=844757da1b09818b84fed23207c6764fbb08cc11
ARG MEDEVIDENCE_SHA256=14d6d784d6b7bb9ddfc13fded85d09be6b7e029007e648285e9ead8ea647b705
RUN mkdir -p data/raw \
    && curl -fsSL -o data/raw/medEvidence.csv \
       "https://huggingface.co/datasets/clcp/med-evidence/resolve/${MEDEVIDENCE_REVISION}/medEvidence.csv" \
    && echo "${MEDEVIDENCE_SHA256}  data/raw/medEvidence.csv" | sha256sum -c -

COPY bench/ bench/
COPY app/api/pyproject.toml app/api/uv.lock app/api/
COPY app/api/src/ app/api/src/
RUN cd app/api && uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim-bookworm AS runtime

RUN groupadd --system app && useradd --system --gid app --home /srv app
WORKDIR /srv
COPY --from=build --chown=app:app /srv/app/api/.venv /srv/.venv
COPY --from=build --chown=app:app /srv/data /srv/data
# Committed benchmark results, used by /api/parity. Absent until the scored run lands.
COPY --chown=app:app results/ /srv/results/

ENV PATH="/srv/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    CORROBORATE_TRUST_PROXY=1 \
    CORROBORATE_DATASET=/srv/data/raw/medEvidence.csv \
    CORROBORATE_PARITY_BASELINE=/srv/results/hydragraph/run1.jsonl

USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status == 200 else 1)"
CMD ["python", "-m", "corroborate_api"]

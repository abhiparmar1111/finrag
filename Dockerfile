# syntax=docker/dockerfile:1
# FinRAG API image: FastAPI service, web page and MCP code; no data, no index, no secrets.
#   docker compose --profile api up -d --build

ARG PYTHON_IMAGE=python:3.12-slim-trixie
# Keep in step with `uv --version` on your machine, so the lock file is read the same way.
ARG UV_VERSION=0.13.10

FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

# ---- build: resolve the locked dependencies into /app/.venv and download the models ----
FROM ${PYTHON_IMAGE} AS builder
COPY --from=uv /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0
WORKDIR /app

# Dependencies first: this layer is rebuilt only when pyproject.toml or uv.lock change.
# --no-default-groups leaves out the dev and parse groups (pytest, Docling, torch).
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-default-groups --no-install-project

# Then the project itself, installed as a package (not editable), so the runtime needs no src/.
COPY . /app
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-default-groups --no-editable

# The models the server loads, fetched once into a build cache and copied into the image,
# so a container starts without downloading anything.
RUN --mount=type=cache,target=/root/.cache/fastembed \
    FASTEMBED_CACHE_PATH=/root/.cache/fastembed /app/.venv/bin/python scripts/download_models.py \
    && cp -a /root/.cache/fastembed /opt/models

# ---- runtime: the interpreter, the virtual environment and the models; nothing else ----
# HF_HUB_OFFLINE: the image never downloads models; a missing one fails loudly at startup.
FROM ${PYTHON_IMAGE} AS runtime
RUN groupadd --system app && useradd --system --gid app --home-dir /app --no-create-home app \
    && mkdir -p /app/data/cache \
    && chown -R app:app /app/data
COPY --from=builder --chown=app:app /opt/models /opt/models
COPY --from=builder /app/.venv /app/.venv

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    FASTEMBED_CACHE_PATH=/opt/models \
    HF_HUB_OFFLINE=1 \
    FINRAG_DATA_DIR=/app/data
WORKDIR /app
USER app
EXPOSE 8000

# /health answers once the app is up; model loading takes a while, hence the start period.
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]

CMD ["uvicorn", "finrag.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]

# ---- demo: the runtime plus the local-mode index and filing list, for a host with no Qdrant ----
#   scripts/stage_demo_data.sh ../finrag/data
#   docker build --target demo --build-context demo_data=build/demo-data -t finrag-demo .
FROM runtime AS demo
COPY --from=demo_data --chown=app:app qdrant /app/data/qdrant
COPY --from=demo_data --chown=app:app raw /app/data/raw
# With FINRAG_QDRANT_URL unset, open_client serves the baked-in index in local mode.
# The limits protect a public URL; a deployment can override them.
ENV FINRAG_DEMO_REQUESTS_PER_MINUTE=5 \
    FINRAG_DEMO_ANSWERS_PER_DAY=100
# Cloud Run's front end sets X-Forwarded-For; trusting it makes request.client the visitor,
# which the per-visitor limit needs. Only Google's front end can reach the container there.
CMD ["uvicorn", "finrag.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips=*"]

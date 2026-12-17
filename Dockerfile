# All-in-one container running BOTH the LiveKit Voice Agent Worker AND the FastAPI Web UI / Token Server.
# Works out of the box on Render (Free Docker Web Service), Hugging Face Spaces (Free 2 vCPU / 16 GB RAM), and Docker.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    FASTEMBED_CACHE_PATH=/app/.cache/fastembed \
    HF_HOME=/app/.cache/huggingface \
    PORT=7860

WORKDIR /app

# Install uv for fast, reproducible Python dependency resolution
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Copy dependency manifests first for Docker layer caching
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy application source
COPY . .
RUN uv sync --frozen --no-dev && chmod +x /app/docker-entrypoint.sh

# Pre-download core WA WWC Check documents and build the Qdrant RAG index + FastEmbed cache at build time
RUN .venv/bin/python scrape_docs.py && .venv/bin/python ingest.py

EXPOSE 7860

CMD ["/app/docker-entrypoint.sh"]

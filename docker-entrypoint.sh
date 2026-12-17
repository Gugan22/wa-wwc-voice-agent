#!/usr/bin/env bash
set -euo pipefail

cd /app

# Ensure WA WWC docs and Qdrant index exist (pre-built in Docker image, rebuilt automatically if missing)
if [ ! -f "data/docs/catalog.json" ]; then
  echo "[startup] Downloading WA WWC core documents..."
  .venv/bin/python scrape_docs.py
fi

if [ ! -d "data/qdrant" ]; then
  echo "[startup] Building Qdrant vector index..."
  .venv/bin/python ingest.py
fi

# Start the LiveKit Voice Agent Worker in background (production mode)
echo "[startup] Starting LiveKit voice agent worker..."
.venv/bin/python -m voice_agent.main start &
WORKER_PID=$!

cleanup() {
  echo "[shutdown] Stopping LiveKit voice worker (PID $WORKER_PID)..."
  kill "$WORKER_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# Start the FastAPI Web UI & Token Server in foreground on $PORT (7860 on HF Spaces, 10000 on Render)
LISTEN_PORT="${PORT:-7860}"
echo "[startup] Starting Web UI & Token Server on 0.0.0.0:${LISTEN_PORT}..."
exec .venv/bin/uvicorn web.server:app --host 0.0.0.0 --port "${LISTEN_PORT}"

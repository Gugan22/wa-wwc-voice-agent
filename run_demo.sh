#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "============================================================"
echo " WA Working with Children Check — AI Voice Assistant Demo"
echo "============================================================"

if ! command -v uv >/dev/null 2>&1; then
  echo "[ERROR] 'uv' is not installed. Please see SETUP_GUIDE.md to install it."
  exit 1
fi

echo "[1/4] Syncing Python environment..."
uv sync

if [ ! -f "data/docs/catalog.json" ]; then
  echo "[2/4] Downloading official WA WWC Check core documents..."
  uv run python scrape_docs.py
else
  echo "[2/4] WA WWC Check documents already downloaded (skipping)."
fi

if [ ! -d "data/qdrant" ]; then
  echo "[3/4] Building local Qdrant RAG vector index..."
  uv run python ingest.py
else
  echo "[3/4] Qdrant RAG vector index already exists (skipping)."
fi

echo "[4/4] Starting LiveKit voice worker and Web UI..."
uv run python -m voice_agent.main dev &
WORKER_PID=$!

cleanup() {
  echo ""
  echo "Shutting down voice worker (PID $WORKER_PID)..."
  kill "$WORKER_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

sleep 3
echo ""
echo "============================================================"
echo " Ready! Open http://localhost:8000 in your browser."
echo " Press Ctrl+C in this window to stop both servers."
echo "============================================================"
echo ""

uv run python -m web.server

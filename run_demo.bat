@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo  WA Working with Children Check - AI Voice Assistant Demo
echo ============================================================

where uv >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] 'uv' is not installed. Please see SETUP_GUIDE.md to install it.
    pause
    exit /b 1
)

echo [1/4] Syncing Python environment...
uv sync || exit /b 1

if not exist "data\docs\catalog.json" (
    echo [2/4] Downloading official WA WWC Check core documents...
    uv run python scrape_docs.py || exit /b 1
) else (
    echo [2/4] WA WWC Check documents already downloaded.
)

if not exist "data\qdrant" (
    echo [3/4] Building local Qdrant RAG vector index...
    uv run python ingest.py || exit /b 1
) else (
    echo [3/4] Qdrant RAG vector index already exists.
)

echo [4/4] Starting LiveKit voice worker in a new window...
start "WA WWC Voice Worker" cmd /k "uv run python -m voice_agent.main dev"

timeout /t 3 /nobreak >nul
echo.
echo ============================================================
echo  Ready! Opening http://localhost:8000 in your browser...
echo  Close both terminal windows when finished.
echo ============================================================
start "" "http://localhost:8000"

uv run python -m web.server

# WA Working with Children Check — AI Voice Assistant

A real-time AI voice assistant built with **LiveKit Agents**, **LiveKit Cloud Inference** (STT, LLM, TTS, and Turn Detection), **FastEmbed + Qdrant RAG**, and a **FastAPI + WebRTC Web UI**, grounded in official Western Australia [Working with Children (WWC) Check Resources](https://www.wa.gov.au/government/document-collections/working-children-check-resources).

- **New here / non-technical?** Start with the step-by-step **[Setup & Startup Guide (`SETUP_GUIDE.md`)](./SETUP_GUIDE.md)** (includes one-command `run_demo.sh` / `run_demo.bat` launchers and free 1-click cloud hosting).
- **Running a live demo?** Follow the **[Demo Guide & Example Conversations (`DEMO_GUIDE.md`)](./DEMO_GUIDE.md)**.

## Free Public Hosting (No Credit Card Required)

| Platform | What It Runs | 1-Click Deploy |
|---|---|---|
| **Render (Free Docker)** | **All-in-one**: Web UI + Token API + LiveKit Voice Worker + Qdrant RAG | [![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Gugan22/wa-wwc-voice-agent) |
| **Vercel (Free Hobby)** | **Web UI + Token API + Instant Search** *(pair with running voice worker)* | [![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2FGugan22%2Fwa-wwc-voice-agent) |
| **Hugging Face Spaces (Free 16 GB RAM)** | **All-in-one**: Web UI + Token API + LiveKit Voice Worker + Qdrant RAG | Create a **Docker Space** (Blank template) on [huggingface.co/new-space](https://huggingface.co/new-space) and push or import this repo (uses `Dockerfile`, port `7860`). |

## Architecture

- **Voice Runtime (`voice_agent/main.py`)**: LiveKit `AgentServer` + `AgentSession` using LiveKit Cloud Inference (`deepgram/nova-3` STT, `openai/gpt-4.1-mini` LLM, `inworld/inworld-tts-2` TTS, and LiveKit `TurnDetector`) — requiring **only** LiveKit Cloud credentials (no separate LLM/STT/TTS API keys).
- **Document Pipeline (`scrape_docs.py`, `ingest.py`)**: Downloads the 45 core PDF & DOCX resources from WA.gov.au (Application process, 18 Categories of child-related work, Exemptions, and Sector factsheets), catalogs all 62 official links in `data/docs/catalog.json`, chunks pages with metadata, embeds locally via ONNX FastEmbed (`sentence-transformers/all-MiniLM-L6-v2`), and indexes into local Qdrant (`data/qdrant`).
- **Agent Tools (`wwc_agent/tools.py`)**:
  - `search_wwc_resources` — Semantic Qdrant RAG search with document codes (`APP01`, `CAT04`, `CRW03`, `ORG05`) and page citations.
  - `check_wwc_eligibility` — Guided assessment against the 18 WA child-related work categories and exemptions (parent volunteer `CRW03`, overnight camp exceptions, under-18 volunteers, one-off national events `CRW02`).
  - `find_official_resource` — Looks up official WA WWC forms, guides, infographics, and factsheets with download URLs.
  - `escalate_to_wwc_unit` — Logs a structured escalation reference in `data/escalations.jsonl` and provides official WA WWC Screening Unit contact channels (`1800 883 979`, `checkquery@communities.wa.gov.au`, TIS National `131 450`, NRS).
- **Token Server & Web UI (`web/server.py`, `web/static/`)**: Mints short-lived LiveKit room JWTs, streams live citations and transcripts over the LiveKit `wwc_events` data channel, supports both microphone voice and text fallback (`lk.chat`), and provides an instant Qdrant RAG search & resource catalog explorer.

## Quick Start

```bash
# 1. Install dependencies
uv sync

# 2. Configure LiveKit credentials in .env (copy from .env.example)
cp .env.example .env

# 3. Scrape & download core WA WWC documents
.venv/bin/python scrape_docs.py

# 4. Build the local Qdrant vector index
.venv/bin/python ingest.py

# 5. Start the LiveKit voice agent worker (connects to LiveKit Cloud)
.venv/bin/python -m voice_agent.main dev

# (Or run local terminal audio mode)
.venv/bin/python -m voice_agent.main console

# 6. Start the Web UI & LiveKit token server (in a second terminal)
.venv/bin/python -m web.server
```

## Example Questions to Ask

- *"Do I need a WWC Check as a parent volunteer at my child's football club?"*
- *"Does the parent volunteer exemption apply to an overnight school camp?"*
- *"How do I set up multi-factor authentication on an existing WWC account?"*
- *"Which form do I use to update my contact details or change my name?"*
- *"I want to speak to a human officer at the WWC Screening Unit."*

## Disclaimer

This assistant provides general information based on Western Australia's Working with Children Check resources under the *Working with Children (Screening) Act 2004*. It is not legal advice. For specific circumstances or official screening queries, contact the WA WWC Screening Unit on **1800 883 979**.

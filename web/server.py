"""FastAPI LiveKit token server, RAG search API, and static Web UI host."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from livekit import api as lk_api
from pydantic import BaseModel

from config import settings
from wwc_agent.knowledge import WWC_UNIT_CONTACTS, find_catalog_entries, load_catalog
from wwc_agent.rag import get_qdrant_client, retrieve

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="WA Working with Children Check — Voice Agent API",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class TokenRequest(BaseModel):
    participant_name: str = "WA Caller"
    room_name: str | None = None


@app.get("/")
async def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict:
    catalog = load_catalog()
    indexed_chunks = 0
    rag_ready = False
    try:
        client = get_qdrant_client()
        indexed_chunks = client.get_collection(settings.collection_name).points_count or 0
        rag_ready = indexed_chunks > 0
    except Exception:
        rag_ready = False

    return {
        "status": "ok",
        "rag_ready": rag_ready,
        "indexed_chunks": indexed_chunks,
        "catalog_count": len(catalog),
        "core_docs_downloaded": sum(1 for c in catalog if c.get("downloaded")),
        "livekit_url": settings.livekit_url,
        "models": {
            "llm": settings.llm_model,
            "stt": settings.stt_model,
            "tts": f"{settings.tts_model} ({settings.tts_voice})",
        },
    }


@app.post("/api/token")
async def create_livekit_token(req: TokenRequest) -> dict:
    """Mint a short-lived LiveKit room JWT for browser WebRTC voice/text sessions."""
    room_name = (req.room_name or "").strip() or f"wa-wwc-{uuid.uuid4().hex[:8]}"
    identity = f"caller-{uuid.uuid4().hex[:6]}"
    participant_name = (req.participant_name or "WA Caller").strip()[:60]

    try:
        token = (
            lk_api.AccessToken(settings.livekit_api_key, settings.livekit_api_secret)
            .with_identity(identity)
            .with_name(participant_name)
            .with_grants(
                lk_api.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=True,
                )
            )
            .to_jwt()
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate LiveKit token: {exc}") from exc

    return {
        "url": settings.livekit_url,
        "token": token,
        "room": room_name,
        "identity": identity,
    }


@app.get("/api/catalog")
async def get_catalog(
    q: str = Query(default="", description="Optional search filter"),
    section: str = Query(default="", description="Optional section filter"),
) -> dict:
    if q.strip():
        items = find_catalog_entries(q.strip(), limit=30)
    else:
        items = load_catalog()

    if section.strip():
        items = [i for i in items if i.get("section", "").lower() == section.strip().lower()]

    sections = sorted({c["section"] for c in load_catalog()})
    return {
        "count": len(items),
        "sections": sections,
        "contacts": WWC_UNIT_CONTACTS,
        "resources": items,
    }


@app.get("/api/search")
async def search_rag(
    q: str = Query(..., min_length=2, description="Semantic query over indexed WA WWC documents"),
    top_k: int = Query(default=5, ge=1, le=10),
) -> dict:
    try:
        chunks = retrieve(q, top_k=top_k)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {
        "query": q,
        "results": [
            {
                "code": c.get("doc_code", ""),
                "title": c.get("doc_title", ""),
                "section": c.get("section", ""),
                "page": c.get("page", 1),
                "score": c.get("score", 0.0),
                "url": c.get("url", ""),
                "excerpt": c.get("raw_text", ""),
            }
            for c in chunks
        ],
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "web.server:app",
        host=settings.web_host,
        port=settings.web_port,
        reload=False,
    )

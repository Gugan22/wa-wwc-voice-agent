"""Central configuration for the WA Working with Children Check Voice Agent."""

import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # LiveKit Configuration
    livekit_url: str
    livekit_api_key: str
    livekit_api_secret: str

    # LiveKit Inference Models (handled via LiveKit Cloud, no extra API keys)
    llm_model: str = "openai/gpt-4.1-mini"
    stt_model: str = "deepgram/nova-3"
    stt_language: str = "en"
    tts_model: str = "inworld/inworld-tts-2"
    tts_voice: str = "Ashley"

    # WA WWC Source & Document Ingestion
    source_url: str = (
        "https://www.wa.gov.au/government/document-collections/"
        "working-children-check-resources"
    )
    docs_dir: str = str(BASE_DIR / "data" / "docs")
    catalog_path: str = str(BASE_DIR / "data" / "docs" / "catalog.json")
    escalations_path: str = str(BASE_DIR / "data" / "escalations.jsonl")

    # Embedding & Vector Store
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    qdrant_path: str = str(BASE_DIR / "data" / "qdrant")
    collection_name: str = "wa_wwc_docs"
    chunk_size: int = 700
    chunk_overlap: int = 120

    # Web Server (respects PORT set automatically by Render / Hugging Face Spaces / Cloud Run)
    web_host: str = "0.0.0.0"
    web_port: int = int(os.environ.get("PORT", os.environ.get("WEB_PORT", "8000")))


settings = Settings()

# Ensure LiveKit SDKs see the credentials in environment variables
os.environ.setdefault("LIVEKIT_URL", settings.livekit_url)
os.environ.setdefault("LIVEKIT_API_KEY", settings.livekit_api_key)
os.environ.setdefault("LIVEKIT_API_SECRET", settings.livekit_api_secret)

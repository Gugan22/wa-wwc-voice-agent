"""Qdrant semantic retrieval and context formatting for WA WWC Check documents.

Uses a short file lock when hydrating an in-memory Qdrant mirror from the on-disk
Qdrant store (`./data/qdrant`) so multiple processes (LiveKit worker children,
FastAPI web server, CLI scripts) can query concurrently without embedded Qdrant
file-lock collisions.
"""

from __future__ import annotations

import sys
from pathlib import Path
from threading import Lock

from fastembed import TextEmbedding
from filelock import FileLock
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from config import settings

_lock = Lock()
_embedder: TextEmbedding | None = None
_client: QdrantClient | None = None


def get_embedder() -> TextEmbedding:
    global _embedder
    with _lock:
        if _embedder is None:
            _embedder = TextEmbedding(model_name=settings.embedding_model)
        return _embedder


def _load_qdrant_memory_mirror() -> QdrantClient:
    """Safely read vectors & payloads from disk Qdrant into a fast in-memory Qdrant client."""
    qdrant_dir = Path(settings.qdrant_path)
    lock_file = qdrant_dir.parent / f"{qdrant_dir.name}.read.lock"
    lock_file.parent.mkdir(parents=True, exist_ok=True)

    with FileLock(str(lock_file), timeout=20):
        disk_client = QdrantClient(path=str(qdrant_dir))
        try:
            if not disk_client.collection_exists(settings.collection_name):
                raise RuntimeError(
                    f"Qdrant collection '{settings.collection_name}' not found at "
                    f"'{qdrant_dir}'. Run `python ingest.py` first."
                )

            info = disk_client.get_collection(settings.collection_name)
            vec_params = info.config.params.vectors
            vector_size = vec_params.size if hasattr(vec_params, "size") else 384

            all_points: list[PointStruct] = []
            offset = None
            while True:
                records, offset = disk_client.scroll(
                    collection_name=settings.collection_name,
                    limit=256,
                    offset=offset,
                    with_payload=True,
                    with_vectors=True,
                )
                for rec in records:
                    all_points.append(
                        PointStruct(
                            id=rec.id,
                            vector=rec.vector,
                            payload=rec.payload,
                        )
                    )
                if offset is None:
                    break
        finally:
            disk_client.close()

    mem_client = QdrantClient(":memory:")
    mem_client.create_collection(
        collection_name=settings.collection_name,
        vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
    )
    if all_points:
        for start in range(0, len(all_points), 256):
            mem_client.upsert(
                collection_name=settings.collection_name,
                points=all_points[start : start + 256],
            )
    return mem_client


def get_qdrant_client() -> QdrantClient:
    global _client
    with _lock:
        if _client is None:
            _client = _load_qdrant_memory_mirror()
        return _client


def retrieve(
    query: str,
    top_k: int = 5,
    section: str | None = None,
    doc_code: str | None = None,
) -> list[dict]:
    """Embed the query locally and return the top-k matching WA WWC document chunks."""
    embedder = get_embedder()
    client = get_qdrant_client()

    query_vector = next(embedder.embed([query])).tolist()

    conditions = []
    if section:
        conditions.append(FieldCondition(key="section", match=MatchValue(value=section)))
    if doc_code:
        conditions.append(
            FieldCondition(
                key="doc_code",
                match=MatchValue(value=doc_code.upper().replace(" ", "")),
            )
        )
    query_filter = Filter(must=conditions) if conditions else None

    hits = client.query_points(
        collection_name=settings.collection_name,
        query=query_vector,
        query_filter=query_filter,
        limit=top_k,
        with_payload=True,
    )

    results: list[dict] = []
    for point in hits.points:
        payload = dict(point.payload or {})
        payload["score"] = round(float(point.score), 4)
        results.append(payload)
    return results


def format_retrieved_context(chunks: list[dict]) -> str:
    """Format retrieved chunks cleanly for LLM grounding with citations."""
    if not chunks:
        return "No directly matching passages were found in the indexed WA WWC documents."

    parts: list[str] = []
    for i, chunk in enumerate(chunks, start=1):
        code = chunk.get("doc_code") or "DOC"
        title = chunk.get("doc_title", "WA WWC Resource")
        page = chunk.get("page", 1)
        url = chunk.get("url", settings.source_url)
        score = chunk.get("score", 0.0)
        raw_text = chunk.get("raw_text") or chunk.get("chunk_text", "")
        parts.append(
            f"[Source {i}: {code} - {title} (p.{page}, relevance={score})]\n"
            f"URL: {url}\n"
            f"{raw_text}"
        )
    return "\n\n---\n\n".join(parts)


def main() -> None:
    """CLI utility to test Qdrant retrieval standalone."""
    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "Do parent volunteers need a WWC check?"
    print(f"Query: {query}\n")
    chunks = retrieve(query, top_k=4)
    print(format_retrieved_context(chunks))


if __name__ == "__main__":
    main()

"""Parse downloaded WA WWC PDF/DOCX documents and index chunks into local Qdrant."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

import pymupdf
from docx import Document as DocxDocument
from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from config import settings


def normalize_text(text: str) -> str:
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf_pages(file_path: Path) -> list[tuple[int, str]]:
    """Extract cleaned text per page from a PDF file."""
    pages: list[tuple[int, str]] = []
    with pymupdf.open(file_path) as doc:
        for page_num, page in enumerate(doc, start=1):
            raw = page.get_text("text") or ""
            cleaned = normalize_text(raw)
            if cleaned:
                pages.append((page_num, cleaned))
    return pages


def extract_docx_sections(file_path: Path) -> list[tuple[int, str]]:
    """Extract cleaned paragraphs and table rows from a DOCX file."""
    doc = DocxDocument(str(file_path))
    blocks: list[str] = []
    for para in doc.paragraphs:
        txt = para.text.strip()
        if txt:
            blocks.append(txt)
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells if c.text.strip()]
            if cells:
                blocks.append(" | ".join(cells))
    full_text = normalize_text("\n\n".join(blocks))
    return [(1, full_text)] if full_text else []


def chunk_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Split text along paragraph/sentence boundaries with overlap."""
    if len(text) <= chunk_size:
        return [text]

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(para) > chunk_size:
            # Flush current buffer first
            if current:
                chunks.append(current.strip())
                current = ""
            # Split long paragraph by sentence or fixed window
            sentences = re.split(r"(?<=[.!?])\s+", para)
            buf = ""
            for sent in sentences:
                if len(buf) + len(sent) + 1 <= chunk_size:
                    buf = f"{buf} {sent}".strip()
                else:
                    if buf:
                        chunks.append(buf)
                    if len(sent) > chunk_size:
                        step = max(chunk_size - chunk_overlap, 100)
                        for start in range(0, len(sent), step):
                            piece = sent[start : start + chunk_size].strip()
                            if piece:
                                chunks.append(piece)
                        buf = ""
                    else:
                        buf = sent
            if buf:
                current = buf
        elif len(current) + len(para) + 2 <= chunk_size:
            current = f"{current}\n\n{para}".strip() if current else para
        else:
            if current:
                chunks.append(current.strip())
                overlap_tail = current[-chunk_overlap:].strip() if chunk_overlap > 0 else ""
                current = f"{overlap_tail}\n\n{para}".strip() if overlap_tail else para
            else:
                current = para

    if current:
        chunks.append(current.strip())

    return chunks


def build_chunks_from_catalog() -> list[dict]:
    catalog_path = Path(settings.catalog_path)
    if not catalog_path.exists():
        raise FileNotFoundError(
            f"Catalog not found at {catalog_path}. Run `python scrape_docs.py` first."
        )

    docs_dir = Path(settings.docs_dir)
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    all_chunks: list[dict] = []
    processed_docs = 0

    for entry in catalog:
        if not entry.get("downloaded"):
            continue
        file_path = docs_dir / entry["filename"]
        if not file_path.exists():
            continue

        ext = entry["file_type"].lower()
        try:
            if ext == "pdf":
                pages = extract_pdf_pages(file_path)
            elif ext == "docx":
                pages = extract_docx_sections(file_path)
            else:
                continue
        except Exception as exc:
            print(f"[WARN] Failed parsing {file_path.name}: {exc}")
            continue

        processed_docs += 1
        code = entry.get("code") or ""
        title = entry["title"]
        section = entry["section"]
        url = entry["url"]

        for page_num, page_text in pages:
            pieces = chunk_text(page_text, settings.chunk_size, settings.chunk_overlap)
            for idx, piece in enumerate(pieces):
                header = f"[{code + ' - ' if code else ''}{title} | {section} | p.{page_num}]"
                all_chunks.append(
                    {
                        "doc_code": code,
                        "doc_title": title,
                        "section": section,
                        "page": page_num,
                        "chunk_index": idx,
                        "url": url,
                        "filename": entry["filename"],
                        "chunk_text": f"{header}\n{piece}",
                        "raw_text": piece,
                    }
                )

    print(f"[OK] Parsed {processed_docs} documents into {len(all_chunks)} chunks.")
    return all_chunks


def ingest() -> None:
    chunks = build_chunks_from_catalog()
    if not chunks:
        raise RuntimeError("No chunks produced. Ensure documents were downloaded.")

    print(f"Loading FastEmbed model: {settings.embedding_model} ...")
    embedder = TextEmbedding(model_name=settings.embedding_model)

    texts = [c["chunk_text"] for c in chunks]
    print(f"Embedding {len(texts)} chunks locally (ONNX)...")
    vectors = [vec.tolist() for vec in embedder.embed(texts)]
    vector_dim = len(vectors[0])

    qdrant_dir = Path(settings.qdrant_path)
    qdrant_dir.mkdir(parents=True, exist_ok=True)
    client = QdrantClient(path=str(qdrant_dir))

    if client.collection_exists(settings.collection_name):
        client.delete_collection(settings.collection_name)

    client.create_collection(
        collection_name=settings.collection_name,
        vectors_config=VectorParams(size=vector_dim, distance=Distance.COSINE),
    )

    points = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector=vec,
            payload=chunk,
        )
        for vec, chunk in zip(vectors, chunks)
    ]

    batch_size = 128
    for start in range(0, len(points), batch_size):
        client.upsert(
            collection_name=settings.collection_name,
            points=points[start : start + batch_size],
        )

    count = client.get_collection(settings.collection_name).points_count
    client.close()
    print(
        f"[OK] Indexed {count} vectors (dim={vector_dim}) into "
        f"Qdrant collection '{settings.collection_name}' at '{qdrant_dir}'."
    )


if __name__ == "__main__":
    ingest()

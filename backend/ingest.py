"""Build the Chroma index from every corpus file in DATA_DIR.

Run from the backend/ directory after dropping corpus files into data/raw/::

    python ingest.py

Supported inputs:
  - .txt / .csv / .tsv / .md : one chunk per non-empty line (word lists,
    example-sentence collections such as Tatoeba).
  - .pdf                     : extracted text split into ~600-char passages
    (grammar references such as the OER ESL textbook).

Chunks are embedded through the local Ollama embedding model and upserted with
deterministic ids, so re-running after adding files is idempotent.
"""

import asyncio
import logging
from pathlib import Path

import chromadb
from pypdf import PdfReader

from app import ollama_client
from app.config import Settings, get_settings
from app.rag import COLLECTION_NAME

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_TEXT_SUFFIXES = {".txt", ".csv", ".tsv", ".md"}
_EMBED_BATCH = 32
_PDF_CHUNK_CHARS = 600


def _read_chunks(path: Path) -> list[str]:
    """Turn one corpus file into a list of text chunks based on its type."""
    if path.suffix.lower() == ".pdf":
        return _chunk_pdf(path)
    if path.suffix.lower() in _TEXT_SUFFIXES:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        return [line.strip() for line in lines if line.strip()]
    return []


def _chunk_pdf(path: Path) -> list[str]:
    reader = PdfReader(str(path))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    buffer = ""
    for para in paragraphs:
        if len(buffer) + len(para) < _PDF_CHUNK_CHARS:
            buffer = f"{buffer} {para}".strip()
        else:
            if buffer:
                chunks.append(buffer)
            buffer = para
    if buffer:
        chunks.append(buffer)
    return chunks


async def _embed_all(chunks: list[str], *, settings: Settings) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(chunks), _EMBED_BATCH):
        batch = chunks[start : start + _EMBED_BATCH]
        vectors.extend(
            await ollama_client.embed_texts(
                batch,
                model=settings.embed_model,
                base_url=settings.ollama_base_url,
            )
        )
        logger.info("embedded %d/%d chunks", min(start + _EMBED_BATCH, len(chunks)), len(chunks))
    return vectors


async def main() -> None:
    settings = get_settings()
    data_dir = Path(settings.data_path)
    files = sorted(p for p in data_dir.glob("*") if p.suffix.lower() in _TEXT_SUFFIXES | {".pdf"})
    if not files:
        logger.warning("no corpus files found in %s — add .txt/.pdf files first", data_dir)
        return

    client = chromadb.PersistentClient(path=settings.chroma_path)
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"}
    )

    for path in files:
        chunks = _read_chunks(path)
        if not chunks:
            continue
        vectors = await _embed_all(chunks, settings=settings)
        collection.upsert(
            ids=[f"{path.name}:{i}" for i in range(len(chunks))],
            documents=chunks,
            embeddings=vectors,
            metadatas=[{"source": path.stem} for _ in chunks],
        )
        logger.info("indexed %d chunks from %s", len(chunks), path.name)

    logger.info("done — collection now holds %d chunks", collection.count())


if __name__ == "__main__":
    asyncio.run(main())

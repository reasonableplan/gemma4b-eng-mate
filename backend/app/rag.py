"""Retrieval-augmented answering over the local English-study corpus.

The engine is a process singleton (`get_rag_engine`) so the Chroma client and
its on-disk collection are opened once and injected via `Depends`. Retrieval and
generation both run through the local Ollama models named in settings.

Immersion design: the system prompt forces English-only output regardless of the
user's input language, and grounds every answer in the retrieved corpus chunks
(business vocabulary frequency lists, example sentences, grammar reference).
"""

import logging
from functools import lru_cache

import chromadb

from app import ollama_client
from app.config import Settings, get_settings
from app.schemas import Source

logger = logging.getLogger(__name__)

COLLECTION_NAME = "english_study"

_SYSTEM_PROMPT = (
    "You are an English tutor for a Korean learner who is studying business "
    "vocabulary and grammar through full immersion. Always reply in clear, "
    "simple English ONLY — never use Korean, even if the question is in Korean. "
    "Ground your explanation in the reference passages provided. When you teach a "
    "word, show how it is used in an example sentence. If the references do not "
    "cover the question, say so briefly and answer from general knowledge. Keep "
    "answers short and easy for an intermediate learner."
)


class RagEngine:
    def __init__(self, *, settings: Settings) -> None:
        self._settings = settings
        self._client = chromadb.PersistentClient(path=settings.chroma_path)
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def count(self) -> int:
        return self._collection.count()

    async def answer(self, question: str) -> tuple[str, list[Source]]:
        """Retrieve grounding passages, then generate an English-only reply."""
        sources = await self._retrieve(question)
        context = self._format_context(sources)
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Reference passages:\n{context}\n\nQuestion: {question}",
            },
        ]
        reply = await ollama_client.chat(
            messages,
            model=self._settings.chat_model,
            base_url=self._settings.ollama_base_url,
        )
        return reply, sources

    async def _retrieve(self, query: str) -> list[Source]:
        if self._collection.count() == 0:
            return []
        vectors = await ollama_client.embed_texts(
            [query],
            model=self._settings.embed_model,
            base_url=self._settings.ollama_base_url,
        )
        result = self._collection.query(
            query_embeddings=vectors,
            n_results=self._settings.top_k,
            include=["documents", "metadatas", "distances"],
        )
        documents = result["documents"][0]
        metadatas = result["metadatas"][0]
        distances = result["distances"][0]
        sources: list[Source] = []
        for text, meta, distance in zip(documents, metadatas, distances):
            sources.append(
                Source(
                    text=text,
                    source=str(meta.get("source", "corpus")),
                    score=round(max(0.0, 1.0 - distance), 3),
                )
            )
        return sources

    @staticmethod
    def _format_context(sources: list[Source]) -> str:
        if not sources:
            return "(no reference passages found)"
        return "\n".join(f"- [{s.source}] {s.text}" for s in sources)


@lru_cache
def get_rag_engine() -> RagEngine:
    return RagEngine(settings=get_settings())

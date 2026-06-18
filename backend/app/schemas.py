"""Request/response models — the typed API contract shared with the frontend."""

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class Source(BaseModel):
    text: str
    source: str
    score: float


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]


class HealthResponse(BaseModel):
    ollama_ok: bool
    chat_model: str
    chat_model_ready: bool
    embed_model: str
    embed_model_ready: bool
    indexed_chunks: int

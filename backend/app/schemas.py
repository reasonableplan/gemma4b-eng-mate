"""Request/response models — the typed API contract shared with the frontend."""

from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["user", "assistant"]


class ChatTurn(BaseModel):
    role: Role
    content: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    mode: str = "everyday"
    # The session owns the history server-side; the client only references it.
    session_id: str


class ChatResponse(BaseModel):
    answer: str


class CreateSessionRequest(BaseModel):
    title: str = ""


class SessionInfo(BaseModel):
    id: str
    title: str
    updated_at: float


class MessageOut(BaseModel):
    role: Role
    content: str


class ModeInfo(BaseModel):
    id: str
    label: str


class HealthResponse(BaseModel):
    ollama_ok: bool
    chat_model: str
    chat_model_ready: bool

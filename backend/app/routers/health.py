"""Health/status endpoint — surfaces whether Ollama and the index are ready."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app import ollama_client
from app.config import Settings, get_settings
from app.ollama_client import OllamaError
from app.rag import RagEngine, get_rag_engine
from app.schemas import HealthResponse

router = APIRouter(prefix="/api", tags=["health"])


def _has_model(installed: list[str], wanted: str) -> bool:
    """Match `gemma3:4b` against `gemma3:4b` and a bare `gemma3` tag alike."""
    return any(name == wanted or name.split(":")[0] == wanted.split(":")[0] for name in installed)


@router.get("/health")
async def health(
    settings: Annotated[Settings, Depends(get_settings)],
    rag: Annotated[RagEngine, Depends(get_rag_engine)],
) -> HealthResponse:
    try:
        installed = await ollama_client.list_models(base_url=settings.ollama_base_url)
        ollama_ok = True
    except OllamaError:
        installed = []
        ollama_ok = False
    return HealthResponse(
        ollama_ok=ollama_ok,
        chat_model=settings.chat_model,
        chat_model_ready=_has_model(installed, settings.chat_model),
        embed_model=settings.embed_model,
        embed_model_ready=_has_model(installed, settings.embed_model),
        indexed_chunks=rag.count(),
    )

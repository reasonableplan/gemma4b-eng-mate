"""Chat endpoint — RAG answer grounded in the English-study corpus."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from starlette.status import HTTP_503_SERVICE_UNAVAILABLE

from app.ollama_client import OllamaError
from app.rag import RagEngine, get_rag_engine
from app.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat")
async def chat(
    request: ChatRequest,
    rag: Annotated[RagEngine, Depends(get_rag_engine)],
) -> ChatResponse:
    try:
        answer, sources = await rag.answer(request.message)
    except OllamaError as exc:
        raise HTTPException(
            status_code=HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Local model unavailable: {exc}",
        ) from exc
    return ChatResponse(answer=answer, sources=sources)

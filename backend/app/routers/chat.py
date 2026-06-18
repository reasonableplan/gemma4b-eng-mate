"""Chat endpoints — multi-turn English conversation with error-correction.

The model returns structured JSON; the engine assembles the ❌/✅/💬 + reply
string. `/chat` returns it as JSON. `/chat/stream` emits it over SSE as a single
`token` then `done`, so the existing streaming frontend keeps working without
change (the reply just appears once it's ready rather than token-by-token).
`/modes` lists the available conversation modes for the UI selector.
"""

import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from starlette.status import HTTP_503_SERVICE_UNAVAILABLE

from app.conversation import ConversationEngine, get_conversation_engine
from app.modes import MODES
from app.ollama_client import OllamaError
from app.schemas import ChatRequest, ChatResponse, ModeInfo

router = APIRouter(prefix="/api", tags=["chat"])


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/modes")
async def list_modes() -> list[ModeInfo]:
    return [ModeInfo(id=mode_id, label=mode["label"]) for mode_id, mode in MODES.items()]


@router.post("/chat")
async def chat(
    request: ChatRequest,
    engine: Annotated[ConversationEngine, Depends(get_conversation_engine)],
) -> ChatResponse:
    try:
        answer = await engine.reply(
            mode=request.mode, history=request.history, message=request.message
        )
    except OllamaError as exc:
        raise HTTPException(
            status_code=HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Local model unavailable: {exc}",
        ) from exc
    return ChatResponse(answer=answer)


@router.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    engine: Annotated[ConversationEngine, Depends(get_conversation_engine)],
) -> StreamingResponse:
    async def _events() -> AsyncIterator[str]:
        try:
            answer = await engine.reply(
                mode=request.mode, history=request.history, message=request.message
            )
            yield _sse("token", {"text": answer})
            yield _sse("done", {})
        except OllamaError as exc:
            yield _sse("error", {"detail": f"Local model unavailable: {exc}"})

    return StreamingResponse(_events(), media_type="text/event-stream")

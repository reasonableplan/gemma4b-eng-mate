"""Chat endpoints — multi-turn English conversation with error-correction.

The model returns structured JSON; the engine assembles the ❌/✅/💬 + reply
string. `/chat` returns it as JSON. `/chat/stream` emits the feedback block first,
then the free-text reply token-by-token, as a series of SSE `token` events ending
in `done`, so the feedback shows immediately and the reply renders as it generates.
`/modes` lists the available conversation modes for the UI selector.

History is server-side: a request carries a `session_id`, the recent turns are
loaded from SQLite and windowed by token budget, and turns that scroll past the
window are folded into the session's fact memory after each reply.
"""

import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from starlette.status import HTTP_404_NOT_FOUND, HTTP_503_SERVICE_UNAVAILABLE

from app import db, memory
from app.config import Settings, get_settings
from app.conversation import ConversationEngine, get_conversation_engine
from app.modes import MODES
from app.ollama_client import OllamaError
from app.schemas import ChatRequest, ChatResponse, ChatTurn, ModeInfo

router = APIRouter(prefix="/api", tags=["chat"])


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _load_context(settings: Settings, session_id: str) -> tuple[dict, list[ChatTurn]]:
    """Fact memory + the recent turns that fit the token budget. 404 if no session."""
    session = db.get_session(settings.db_path, session_id)
    if session is None:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="session not found")
    rows = db.get_messages(settings.db_path, session_id)
    _, kept = memory.select_window(rows, settings.history_token_budget)
    turns = [ChatTurn(role=r["role"], content=r["content"]) for r in kept]
    return session["facts"], turns


async def _persist_and_fold(
    settings: Settings,
    engine: ConversationEngine,
    session_id: str,
    message: str,
    answer: str,
) -> None:
    """Save the turn, seed the title, and fold any newly-displaced turns into facts."""
    db.add_message(settings.db_path, session_id, "user", message)
    db.add_message(settings.db_path, session_id, "assistant", answer)
    db.set_title_if_empty(settings.db_path, session_id, message[:40])

    session = db.get_session(settings.db_path, session_id)
    rows = db.get_messages(settings.db_path, session_id)
    overflow, _ = memory.select_window(rows, settings.history_token_budget)
    new_overflow = [r for r in overflow if r["id"] > session["facts_upto"]]
    if new_overflow:
        facts = await engine.extract_facts(session["facts"], new_overflow)
        db.update_facts(settings.db_path, session_id, facts, new_overflow[-1]["id"])


@router.get("/modes")
async def list_modes() -> list[ModeInfo]:
    return [ModeInfo(id=mode_id, label=mode["label"]) for mode_id, mode in MODES.items()]


@router.post("/chat")
async def chat(
    request: ChatRequest,
    engine: Annotated[ConversationEngine, Depends(get_conversation_engine)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ChatResponse:
    facts, history = _load_context(settings, request.session_id)
    try:
        answer = await engine.reply(
            mode=request.mode, history=history, facts=facts, message=request.message
        )
    except OllamaError as exc:
        raise HTTPException(
            status_code=HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Local model unavailable: {exc}",
        ) from exc
    await _persist_and_fold(settings, engine, request.session_id, request.message, answer)
    return ChatResponse(answer=answer)


@router.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    engine: Annotated[ConversationEngine, Depends(get_conversation_engine)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> StreamingResponse:
    facts, history = _load_context(settings, request.session_id)

    async def _events() -> AsyncIterator[str]:
        parts: list[str] = []
        try:
            async for chunk in engine.reply_stream(
                mode=request.mode, history=history, facts=facts, message=request.message
            ):
                parts.append(chunk)
                yield _sse("token", {"text": chunk})
        except OllamaError as exc:
            yield _sse("error", {"detail": f"Local model unavailable: {exc}"})
            return
        # Persist the turn (fast) before signalling done, then fold facts in the
        # generator's tail — the slow extraction shouldn't delay the client.
        db.add_message(settings.db_path, request.session_id, "user", request.message)
        db.add_message(settings.db_path, request.session_id, "assistant", "".join(parts))
        db.set_title_if_empty(settings.db_path, request.session_id, request.message[:40])
        yield _sse("done", {})

        session = db.get_session(settings.db_path, request.session_id)
        rows = db.get_messages(settings.db_path, request.session_id)
        overflow, _ = memory.select_window(rows, settings.history_token_budget)
        new_overflow = [r for r in overflow if r["id"] > session["facts_upto"]]
        if new_overflow:
            facts_updated = await engine.extract_facts(session["facts"], new_overflow)
            db.update_facts(
                settings.db_path, request.session_id, facts_updated, new_overflow[-1]["id"]
            )

    return StreamingResponse(_events(), media_type="text/event-stream")

"""Session endpoints — create/list/delete chat sessions and load their messages.

The backend is session-aware: history lives in SQLite (see app.db), and the
client references a session by id rather than replaying the transcript.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from starlette.status import HTTP_204_NO_CONTENT, HTTP_404_NOT_FOUND

from app import db
from app.config import Settings, get_settings
from app.schemas import CreateSessionRequest, MessageOut, SessionInfo

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("")
async def create_session(
    request: CreateSessionRequest,
    settings: Annotated[Settings, Depends(get_settings)],
) -> SessionInfo:
    return SessionInfo(**db.create_session(settings.db_path, request.title))


@router.get("")
async def list_sessions(
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[SessionInfo]:
    return [SessionInfo(**s) for s in db.list_sessions(settings.db_path)]


@router.get("/{session_id}/messages")
async def get_messages(
    session_id: str,
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[MessageOut]:
    if db.get_session(settings.db_path, session_id) is None:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="session not found")
    return [
        MessageOut(role=m["role"], content=m["content"])
        for m in db.get_messages(settings.db_path, session_id)
    ]


@router.delete("/{session_id}", status_code=HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: str,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    if not db.delete_session(settings.db_path, session_id):
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="session not found")

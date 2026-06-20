"""SQLite persistence for chat sessions and messages (stdlib sqlite3, zero deps).

A session owns an ordered list of messages plus a `facts` JSON blob — the
incremental fact-memory folded from turns that scrolled out of the context
window. `facts_upto` is the id of the last message already absorbed into facts,
so extraction only ever runs on newly displaced turns (never re-summarizes).

The DB is the single source of truth: the client sends a session_id, not the
history. Connections are opened per call — for a local single-user tool the
volume is tiny and this sidesteps cross-thread connection sharing entirely.
"""

import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from collections.abc import Iterator

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id         TEXT PRIMARY KEY,
    title      TEXT    NOT NULL DEFAULT '',
    facts      TEXT    NOT NULL DEFAULT '{}',
    facts_upto INTEGER NOT NULL DEFAULT 0,
    created_at REAL    NOT NULL,
    updated_at REAL    NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT    NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    role       TEXT    NOT NULL,
    content    TEXT    NOT NULL,
    created_at REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id);
"""


@contextmanager
def _connect(path: str) -> Iterator[sqlite3.Connection]:
    """Open a connection, run the body in a transaction, and always close it.

    `with sqlite3_connection:` only manages the transaction (commit/rollback) —
    it does NOT close the connection, which leaks handles and keeps the DB file
    locked on Windows. This wraps both concerns."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")  # honor ON DELETE CASCADE
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db(path: str) -> None:
    with _connect(path) as conn:
        conn.executescript(_SCHEMA)


def create_session(path: str, title: str = "") -> dict:
    now = time.time()
    sid = uuid.uuid4().hex
    with _connect(path) as conn:
        conn.execute(
            "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (sid, title, now, now),
        )
    return {"id": sid, "title": title, "updated_at": now}


def list_sessions(path: str) -> list[dict]:
    with _connect(path) as conn:
        rows = conn.execute(
            "SELECT id, title, updated_at FROM sessions ORDER BY updated_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_session(path: str, session_id: str) -> dict | None:
    """Return the session with `facts` parsed to a dict, or None if missing."""
    with _connect(path) as conn:
        row = conn.execute(
            "SELECT id, title, facts, facts_upto, updated_at FROM sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
    if row is None:
        return None
    data = dict(row)
    data["facts"] = json.loads(data["facts"])
    return data


def delete_session(path: str, session_id: str) -> bool:
    with _connect(path) as conn:
        cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    return cur.rowcount > 0


def get_messages(path: str, session_id: str) -> list[dict]:
    """All messages for a session in chronological order, each as {id, role, content}."""
    with _connect(path) as conn:
        rows = conn.execute(
            "SELECT id, role, content FROM messages WHERE session_id = ? ORDER BY id",
            (session_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def add_message(path: str, session_id: str, role: str, content: str) -> int:
    """Append a message and bump the session's updated_at. Returns the new id."""
    now = time.time()
    with _connect(path) as conn:
        cur = conn.execute(
            "INSERT INTO messages (session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (session_id, role, content, now),
        )
        conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id))
    return cur.lastrowid


def set_title_if_empty(path: str, session_id: str, title: str) -> None:
    """Seed a session title from its first message (only if still blank)."""
    with _connect(path) as conn:
        conn.execute(
            "UPDATE sessions SET title = ? WHERE id = ? AND title = ''",
            (title, session_id),
        )


def update_facts(path: str, session_id: str, facts: dict, facts_upto: int) -> None:
    with _connect(path) as conn:
        conn.execute(
            "UPDATE sessions SET facts = ?, facts_upto = ? WHERE id = ?",
            (json.dumps(facts, ensure_ascii=False), facts_upto, session_id),
        )

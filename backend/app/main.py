"""FastAPI entrypoint for the English-study RAG service."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import db
from app.config import get_settings
from app.grammar import get_grammar_checker
from app.routers import chat, health, sessions

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start the LanguageTool Java server at boot so the first chat request doesn't
    # pay the server-startup cost; shut it down cleanly on exit.
    get_grammar_checker()
    yield
    get_grammar_checker().close()


app = FastAPI(title="English Study RAG", lifespan=lifespan)

_settings = get_settings()
db.init_db(_settings.db_path)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(chat.router)
app.include_router(sessions.router)

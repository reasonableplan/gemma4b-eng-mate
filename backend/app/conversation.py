"""Two-phase conversation engine.

Phase 1 `_analyze`: structured JSON feedback (judgment only, schema-constrained).
Phase 2 `_generate_reply`: free-text conversational reply (no schema).
`reply` runs both and assembles the ❌/✅/💬 + reply display deterministically,
so the model never formats the feedback and never emits a long free-text field
under schema constraint (which made gemma-4b produce garbage).
"""

import json
import logging
import re
from functools import lru_cache

from app import ollama_client
from app.config import Settings, get_settings
from app.modes import FEEDBACK_SCHEMA, feedback_prompt, reply_prompt
from app.schemas import ChatTurn

logger = logging.getLogger(__name__)

# Cap history so a long chat stays inside gemma's context window.
_MAX_HISTORY_TURNS = 12
# Detecting Korean is mechanical (Hangul syllables) — don't make the model judge
# it; gemma kept misclassifying Korean as an English "correction".
_HANGUL = re.compile(r"[가-힣]")


class ConversationEngine:
    def __init__(self, *, settings: Settings) -> None:
        self._settings = settings

    async def reply(self, *, mode: str, history: list[ChatTurn], message: str) -> str:
        data = await self._analyze(message)
        reply_text = await self._generate_reply(mode, history, message)
        return self._format(data, reply_text)

    async def _analyze(self, message: str) -> dict:
        """Phase 1 — Korean -> translate; English -> structured grammar judgment."""
        if _HANGUL.search(message):
            return {"feedback_type": "korean", "corrections": [], "english": await self._translate(message)}
        raw = await ollama_client.chat(
            [
                {"role": "system", "content": feedback_prompt()},
                {"role": "user", "content": message},
            ],
            model=self._settings.chat_model,
            base_url=self._settings.ollama_base_url,
            options={"temperature": 0.0, "repeat_penalty": self._settings.repeat_penalty, "num_predict": 256},
            format=FEEDBACK_SCHEMA,
        )
        text = raw[raw.find("{"):] if "{" in raw else raw
        try:
            data, _ = json.JSONDecoder().raw_decode(text)
            return data
        except (json.JSONDecodeError, TypeError):
            logger.warning("feedback was not valid JSON; treating as natural: %r", raw[:120])
            return {"feedback_type": "natural", "corrections": [], "english": ""}

    async def _translate(self, message: str) -> str:
        """Render a Korean message as natural English (for the 💬 hint)."""
        raw = await ollama_client.chat(
            [
                {"role": "system", "content": "Translate the Korean into natural English. Output only the English sentence, nothing else."},
                {"role": "user", "content": message},
            ],
            model=self._settings.chat_model,
            base_url=self._settings.ollama_base_url,
            options={"temperature": 0.0, "num_predict": 128},
        )
        return raw.strip().strip('"')

    async def _generate_reply(self, mode: str, history: list[ChatTurn], message: str) -> str:
        """Phase 2 — free-text conversational reply (no schema)."""
        messages = [{"role": "system", "content": reply_prompt(mode)}]
        for turn in history[-_MAX_HISTORY_TURNS:]:
            messages.append({"role": turn.role, "content": turn.content})
        messages.append({"role": "user", "content": message})
        reply = await ollama_client.chat(
            messages,
            model=self._settings.chat_model,
            base_url=self._settings.ollama_base_url,
            options={
                "temperature": self._settings.temperature,
                "repeat_penalty": self._settings.repeat_penalty,
                "num_predict": 256,
            },
        )
        return reply.strip()

    @staticmethod
    def _format(data: dict, reply: str) -> str:
        feedback_type = data.get("feedback_type")
        if feedback_type == "korean":
            feedback = f'💬 In English: "{data.get("english", "").strip()}"'
        elif feedback_type == "correction" and data.get("corrections"):
            feedback = "\n".join(
                f'❌ "{c.get("wrong", "")}" → ✅ **{c.get("fixed", "")}** — {c.get("reason", "")}'
                for c in data["corrections"]
            )
        else:
            feedback = "✅ Sounds natural!"
        return f"{feedback}\n\n{reply}"


@lru_cache
def get_conversation_engine() -> ConversationEngine:
    return ConversationEngine(settings=get_settings())

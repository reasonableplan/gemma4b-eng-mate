"""Two-phase conversation engine.

Phase 1 `_analyze`: structured JSON feedback (judgment only, schema-constrained).
Phase 2 `_generate_reply`: free-text conversational reply (no schema).
`reply` runs both and assembles the ❌/✅/💬 + reply display deterministically,
so the model never formats the feedback and never emits a long free-text field
under schema constraint (which made gemma-4b produce garbage).
"""

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator
from functools import lru_cache

from app import ollama_client
from app.config import Settings, get_settings
from app.grammar import GrammarChecker, get_grammar_checker
from app.memory import FACTS_SCHEMA, facts_prompt, render_facts
from app.modes import FEEDBACK_SCHEMA, feedback_prompt, reply_prompt
from app.schemas import ChatTurn

logger = logging.getLogger(__name__)

# Detecting Korean is mechanical (Hangul syllables) — don't make the model judge
# it; gemma kept misclassifying Korean as an English "correction".
_HANGUL = re.compile(r"[가-힣]")

# gemma sometimes leaks JSON structural tokens into a field's string value (e.g.
# reason = "...look forward to'}],"); the JSON still parses, so the junk reaches
# the feedback line. Strip a trailing run of those tokens before rendering.
_JSON_TAIL = re.compile(r'[\s"}\],]+$')


def _clean_field(text: str) -> str:
    return _JSON_TAIL.sub("", text).strip()


# gemma's contribution to the merge is the only source of false positives (the
# A/B run showed LanguageTool at 0): they're style nitpicks ("more natural",
# "more formal") rather than real errors. Drop a gemma correction whose reason
# reads as pure preference — unless it also names a concrete grammar concept, so
# a genuine fix like "more natural to use past tense" is kept.
_STYLE_MARKERS = {
    "natural", "formal", "informal", "polite", "common", "concise", "precise",
    "fluent", "idiomatic", "smoother", "professional", "colloquial", "phrasing",
    "appropriate", "better", "sounds",
}
_GRAMMAR_MARKERS = {
    "tense", "plural", "singular", "agreement", "preposition", "article",
    "spelling", "verb", "noun", "count", "missing", "gerund", "conjugation",
    "past", "subject",
}


def _is_style_nitpick(correction: dict) -> bool:
    reason = correction.get("reason", "").lower()
    return any(m in reason for m in _STYLE_MARKERS) and not any(
        g in reason for g in _GRAMMAR_MARKERS
    )


def _reply_only(content: str) -> str:
    """Strip the leading ❌/✅/💬 feedback block from a stored assistant turn.

    History stores the full `{feedback}\n\n{reply}` display. Replaying that into
    the reply model makes gemma echo correction markers back into its free-text
    replies, so phase 2 should only ever see the conversational reply itself.
    """
    head, sep, tail = content.partition("\n\n")
    if sep and head.lstrip().startswith(("❌", "✅", "💬")):
        return tail
    return content


class ConversationEngine:
    def __init__(self, *, settings: Settings, grammar: GrammarChecker) -> None:
        self._settings = settings
        self._grammar = grammar

    async def reply(
        self, *, mode: str, history: list[ChatTurn], facts: dict, message: str
    ) -> str:
        # Phases are independent — run them concurrently (~23% faster end-to-end
        # on a single local GPU; the streaming path keeps them ordered so the
        # feedback can be emitted first).
        data, reply_text = await asyncio.gather(
            self._analyze_merged(message),
            self._generate_reply(mode, history, facts, message),
        )
        return self._format(data, reply_text)

    async def reply_stream(
        self, *, mode: str, history: list[ChatTurn], facts: dict, message: str
    ) -> AsyncIterator[str]:
        """Streaming counterpart of reply(): emit the feedback block as soon as
        phase 1 finishes, then stream the free-text reply token-by-token. The
        frontend concatenates the chunks into the same `{feedback}\n\n{reply}`.

        `history` is already windowed by the caller; `facts` is the session's
        folded fact memory, injected into the reply system prompt."""
        data = await self._analyze_merged(message)
        feedback = self._feedback_text(data)
        if feedback:
            yield feedback + "\n\n"
        async for delta in self._generate_reply_stream(mode, history, facts, message):
            yield delta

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
            options={"temperature": 0.0, "repeat_penalty": self._settings.repeat_penalty, "num_predict": 256, "num_ctx": self._settings.num_ctx},
            format=FEEDBACK_SCHEMA,
        )
        text = raw[raw.find("{"):] if "{" in raw else raw
        try:
            data, _ = json.JSONDecoder().raw_decode(text)
            return data
        except (json.JSONDecodeError, TypeError):
            # Don't fall back to "natural": that shows a false ✅ on a sentence we
            # never actually checked. Mark it unchecked so the feedback line is
            # omitted entirely (reply still goes out).
            logger.warning("feedback was not valid JSON; skipping correction: %r", raw[:120])
            return {"feedback_type": "unchecked", "corrections": [], "english": ""}

    async def _analyze_merged(self, message: str) -> dict:
        """Hybrid detection: LanguageTool (deterministic) + gemma (contextual),
        unioned. LanguageTool catches the mechanical errors gemma misses; gemma
        adds the contextual ones LanguageTool lacks a rule for. Korean messages
        skip LanguageTool (en-US would flag every word) and use the gemma path."""
        if _HANGUL.search(message):
            return await self._analyze(message)
        gemma, lt = await asyncio.gather(
            self._analyze(message),
            asyncio.to_thread(self._safe_lt_check, message),
        )
        # Same allow-list as LanguageTool: gemma can also mislabel a name as an
        # error, and the LT-side filter doesn't cover gemma's own corrections.
        ignore = self._grammar.ignore_words
        gemma_corr = [
            c
            for c in gemma.get("corrections", [])
            if not _is_style_nitpick(c) and c.get("wrong", "").lower().strip() not in ignore
        ]
        merged = self._merge_corrections(lt, gemma_corr)
        if merged:
            return {"feedback_type": "correction", "corrections": merged, "english": ""}
        # Neither found anything — keep gemma's verdict (natural / unchecked).
        return gemma

    def _safe_lt_check(self, message: str) -> list[dict]:
        """LanguageTool is an auxiliary detector — a failure must not break the
        turn, so degrade to gemma-only rather than 500 the reply."""
        try:
            return self._grammar.check(message)
        except Exception:
            logger.warning("LanguageTool check failed; using gemma only", exc_info=True)
            return []

    @staticmethod
    def _merge_corrections(primary: list[dict], extra: list[dict]) -> list[dict]:
        """Union the two sources, dropping extras that overlap a primary one (the
        same error flagged twice). LanguageTool is primary — it's deterministic."""
        merged = list(primary)
        seen = {c.get("wrong", "").lower().strip() for c in primary}
        for c in extra:
            w = c.get("wrong", "").lower().strip()
            if not w or any(w in s or s in w for s in seen):
                continue
            merged.append(c)
            seen.add(w)
        return merged

    async def _translate(self, message: str) -> str:
        """Render a Korean message as natural English (for the 💬 hint)."""
        raw = await ollama_client.chat(
            [
                {"role": "system", "content": "Translate the Korean into natural English. Output only the English sentence, nothing else."},
                {"role": "user", "content": message},
            ],
            model=self._settings.chat_model,
            base_url=self._settings.ollama_base_url,
            options={"temperature": 0.0, "num_predict": 128, "num_ctx": self._settings.num_ctx},
        )
        return raw.strip().strip('"')

    def _reply_options(self) -> dict:
        return {
            "temperature": self._settings.temperature,
            "repeat_penalty": self._settings.repeat_penalty,
            "num_predict": 256,
            "num_ctx": self._settings.num_ctx,
        }

    def _reply_messages(
        self, mode: str, history: list[ChatTurn], facts: dict, message: str
    ) -> list[dict[str, str]]:
        """Phase 2 message stack — system prompt (+ fact memory) + recent turns +
        the message. History is already windowed by the caller; assistant turns
        are stripped to the reply only (see _reply_only)."""
        system = reply_prompt(mode)
        facts_text = render_facts(facts)
        if facts_text:
            system += f"\n\nWhat you know about them so far:\n{facts_text}"
        messages = [{"role": "system", "content": system}]
        for turn in history:
            content = _reply_only(turn.content) if turn.role == "assistant" else turn.content
            messages.append({"role": turn.role, "content": content})
        messages.append({"role": "user", "content": message})
        return messages

    async def _generate_reply(
        self, mode: str, history: list[ChatTurn], facts: dict, message: str
    ) -> str:
        """Phase 2 — free-text conversational reply (no schema)."""
        reply = await ollama_client.chat(
            self._reply_messages(mode, history, facts, message),
            model=self._settings.chat_model,
            base_url=self._settings.ollama_base_url,
            options=self._reply_options(),
        )
        return reply.strip()

    async def _generate_reply_stream(
        self, mode: str, history: list[ChatTurn], facts: dict, message: str
    ) -> AsyncIterator[str]:
        """Phase 2, streamed — yields reply content deltas as they arrive."""
        async for delta in ollama_client.chat_stream(
            self._reply_messages(mode, history, facts, message),
            model=self._settings.chat_model,
            base_url=self._settings.ollama_base_url,
            options=self._reply_options(),
        ):
            yield delta

    async def extract_facts(self, prior_facts: dict, rows: list[dict]) -> dict:
        """Fold conversation turns that scrolled out of the window into the fact
        profile — schema-constrained JSON merge (gemma stays stable on short
        structured output; it cannot do free-text summaries). On any failure we
        keep the prior facts: memory is best-effort and must not break the turn."""
        lines = "\n".join(
            f'{r["role"]}: {_reply_only(r["content"]) if r["role"] == "assistant" else r["content"]}'
            for r in rows
        )
        user = (
            f"CURRENT profile:\n{json.dumps(prior_facts, ensure_ascii=False)}\n\n"
            f"NEW conversation:\n{lines}"
        )
        raw = await ollama_client.chat(
            [
                {"role": "system", "content": facts_prompt()},
                {"role": "user", "content": user},
            ],
            model=self._settings.chat_model,
            base_url=self._settings.ollama_base_url,
            options={"temperature": 0.0, "num_predict": 256, "num_ctx": self._settings.num_ctx},
            format=FACTS_SCHEMA,
        )
        text = raw[raw.find("{"):] if "{" in raw else raw
        try:
            data, _ = json.JSONDecoder().raw_decode(text)
            return data
        except (json.JSONDecodeError, TypeError):
            logger.warning("fact extraction returned invalid JSON; keeping prior facts: %r", raw[:120])
            return prior_facts

    @staticmethod
    def _feedback_text(data: dict) -> str:
        feedback_type = data.get("feedback_type")
        if feedback_type == "korean":
            english = data.get("english", "").strip()
            # gemma sometimes mislabels a plain English message as "korean" with an
            # empty english — show nothing rather than a bare 💬 In English: "".
            return f'💬 In English: "{english}"' if english else ""
        corrections = [
            c
            for c in data.get("corrections", [])
            if c.get("wrong", "").strip() and c.get("fixed", "").strip()
        ]
        if feedback_type == "correction":
            # The model flagged an error but every correction was empty/garbage —
            # say nothing rather than a false ✅ that contradicts its own judgment.
            return "\n".join(
                f'❌ "{_clean_field(c.get("wrong", ""))}" → ✅ '
                f'**{_clean_field(c.get("fixed", ""))}** — {_clean_field(c.get("reason", ""))}'
                for c in corrections
            )
        if feedback_type == "unchecked":
            return ""  # couldn't verify — say nothing rather than a false ✅
        return "✅ Sounds natural!"

    @classmethod
    def _format(cls, data: dict, reply: str) -> str:
        feedback = cls._feedback_text(data)
        return f"{feedback}\n\n{reply}" if feedback else reply


@lru_cache
def get_conversation_engine() -> ConversationEngine:
    return ConversationEngine(settings=get_settings(), grammar=get_grammar_checker())

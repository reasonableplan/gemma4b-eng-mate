"""LanguageTool-backed grammar detection for the hybrid checker.

Deterministic rule-engine detection that complements gemma: it reliably catches
the mechanical errors (uncountable nouns, prepositions, agreement, spelling) a
4B model misses or guesses at. A local LanguageTool Java server is started once
(lru_cache singleton, warmed at app startup) and reused; check() is a blocking
call, so callers run it off the event loop.
"""

from functools import lru_cache

import language_tool_python

from app.config import get_settings

# Casual chat: don't nag about sentence-start capitalization or a lowercase "i" —
# learners type informally and these fire on almost every message.
_DISABLED_RULES = {"UPPERCASE_SENTENCE_START", "I_LOWERCASE"}

# Proper nouns LanguageTool's en-US dictionary flags as misspellings but a Korean
# learner types constantly. The capitalized-suggestion rule below already skips
# names whose top suggestion is capitalized (busan->Susan); this seed covers the
# ones whose top suggestion is a lowercase word (juwon->won) and so slip through.
# Extend per-user via Settings.ignore_words (.env IGNORE_WORDS).
_PROPER_NOUN_SEED = frozenset({
    # surnames
    "kim", "lee", "park", "choi", "jung", "jeong", "kang", "cho", "yoon", "jang",
    "lim", "han", "oh", "seo", "shin", "kwon", "hwang", "ahn", "song", "yoo",
    "hong", "jeon", "moon", "yang", "bae", "baek", "nam", "koo", "ko", "ha",
    # places
    "seoul", "busan", "incheon", "daegu", "daejeon", "gwangju", "ulsan", "suwon",
    "gangnam", "hongdae", "itaewon", "myeongdong", "jeju", "gyeongju", "jeonju",
    # common given names (open-ended — add your own via .env)
    "juwon", "jiwon", "minjun", "jisoo", "seoyeon", "jiho", "yuna",
})


class GrammarChecker:
    def __init__(self, *, ignore_words: set[str] = frozenset()) -> None:
        self.ignore_words = _PROPER_NOUN_SEED | {w.lower() for w in ignore_words}
        self._tool = language_tool_python.LanguageTool("en-US")
        self._tool.disabled_rules = _DISABLED_RULES

    def check(self, message: str) -> list[dict]:
        """Return corrections as {wrong, fixed, reason}, in text order."""
        corrections: list[dict] = []
        for m in self._tool.check(message):
            if not m.replacements:
                continue
            if m.category == "TYPOS":
                # A spell match whose top suggestion is capitalized is a proper-noun
                # false positive (busan->Susan); skip it. The allow-list catches the
                # rest (juwon->won), whose lowercase suggestion slips past that test.
                if m.replacements[0][:1].isupper():
                    continue
                if m.matched_text.lower() in self.ignore_words:
                    continue
            corrections.append(
                {"wrong": m.matched_text, "fixed": m.replacements[0], "reason": m.message}
            )
        return corrections

    def close(self) -> None:
        self._tool.close()


@lru_cache
def get_grammar_checker() -> GrammarChecker:
    return GrammarChecker(ignore_words=get_settings().ignore_word_set)

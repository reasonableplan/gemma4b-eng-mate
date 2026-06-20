"""Context-window memory: recent verbatim turns + a folded fact profile.

Two halves of the locked history logic:
  * `select_window` keeps the most recent turns that fit a token budget (the
    verbatim tail), and reports the rest as overflow.
  * `FACTS_SCHEMA` / `facts_prompt` / `render_facts` are the structured fact
    memory that overflow turns get folded into — short enumerated fields, the
    one JSON shape gemma-4b stays reliable on (free-text summaries it cannot do).
"""


def estimate_tokens(text: str) -> int:
    """Rough token count — there is no local gemma tokenizer. ~3 chars/token is a
    deliberate over-estimate for mixed Korean/English so the assembled prompt
    never overruns num_ctx (Ollama would silently truncate from the front)."""
    return len(text) // 3 + 1


def select_window(rows: list[dict], budget: int) -> tuple[list[dict], list[dict]]:
    """Split chronological `rows` into (overflow, kept).

    Keeps the most recent rows whose estimated tokens stay within `budget`; the
    older remainder is overflow. At least one row is always kept (the latest),
    even if it alone exceeds the budget."""
    kept: list[dict] = []
    used = 0
    for row in reversed(rows):
        tokens = estimate_tokens(row["content"])
        if kept and used + tokens > budget:
            break
        used += tokens
        kept.append(row)
    kept.reverse()
    overflow = rows[: len(rows) - len(kept)]
    return overflow, kept


# Fact profile — short, enumerated fields only (gemma-4b stays stable here).
FACTS_SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "level": {"type": "string", "enum": ["beginner", "intermediate", "advanced", "unknown"]},
        "goals": {"type": "array", "maxItems": 5, "items": {"type": "string"}},
        "interests": {"type": "array", "maxItems": 8, "items": {"type": "string"}},
        "recurring_errors": {"type": "array", "maxItems": 8, "items": {"type": "string"}},
    },
    "required": ["name", "level", "goals", "interests", "recurring_errors"],
}

_FACTS_PROMPT = """You maintain a compact memory profile of a Korean English-learner from your conversation with them. Output JSON only.

Given the CURRENT profile and NEW conversation lines, return the UPDATED profile. Merge: keep existing facts, add newly revealed ones, do NOT invent anything not stated. Keep each list short and deduplicated.
- name: the learner's name if they stated it, else "".
- level: beginner | intermediate | advanced | unknown — estimate from their English.
- goals: why they are learning (e.g. travel, business, exam prep).
- interests: topics they bring up (hobbies, food, work, ...).
- recurring_errors: grammar mistakes they repeat (e.g. past tense, articles, prepositions)."""

_LABELS = (("goals", "Goals"), ("interests", "Interests"), ("recurring_errors", "Recurring errors"))


def facts_prompt() -> str:
    return _FACTS_PROMPT


def render_facts(facts: dict) -> str:
    """One line per non-empty fact field, for injection into the reply prompt."""
    lines: list[str] = []
    if facts.get("name"):
        lines.append(f"Name: {facts['name']}")
    level = facts.get("level")
    if level and level != "unknown":
        lines.append(f"Level: {level}")
    for key, label in _LABELS:
        values = [v for v in facts.get(key, []) if v]
        if values:
            lines.append(f"{label}: {', '.join(values)}")
    return "\n".join(lines)

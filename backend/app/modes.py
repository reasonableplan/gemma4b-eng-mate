"""Conversation modes + prompts for the two-phase engine.

Phase 1 (feedback): the model judges the message and returns JSON matching
FEEDBACK_SCHEMA (enforced by Ollama's `format`). All fields are short/enumerated,
so constrained decoding stays stable.

Phase 2 (reply): a normal free-text call generates the conversational reply.
The reply is NOT schema-constrained — a long free-text field under `format`
made gemma-4b emit garbage tokens, whereas free-text replies are clean.

The backend assembles the ❌/✅/💬 display from phase-1 fields, so the model
never formats the feedback itself (no leaked markers / header echoes).
"""

# Schema for phase 1 — short fields only (no free-text reply).
FEEDBACK_SCHEMA = {
    "type": "object",
    "properties": {
        "feedback_type": {"type": "string", "enum": ["correction", "natural", "korean"]},
        "corrections": {
            "type": "array",
            # Bound the array: without a cap, gemma keeps emitting empty correction
            # objects until num_predict truncates the JSON mid-token, which then
            # fails to parse and silently drops the real correction. A cap forces
            # constrained decoding to close the array, so the JSON always completes.
            "maxItems": 4,
            "items": {
                "type": "object",
                "properties": {
                    "wrong": {"type": "string"},
                    "fixed": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["wrong", "fixed", "reason"],
            },
        },
        "english": {"type": "string"},
    },
    "required": ["feedback_type", "corrections", "english"],
}

_FEEDBACK_PROMPT = """You check a Korean learner's English message and output JSON only.

- feedback_type "korean" if the message contains Korean characters. Set english = the natural English version of what they meant. corrections = [].
- feedback_type "correction" if the English has one or more real grammar mistakes. Fill corrections = a list of objects with wrong, fixed, reason for EACH error. Catch: verb tense, subject-verb agreement, missing verb/auxiliary ("music you like?" -> "do you like?"), prepositions ("discuss about" -> "discuss", "until Friday" -> "by Friday", "responsible to" -> "responsible for"), uncountable nouns ("informations" -> "information"), gerunds ("look forward to hear" -> "hearing"), word confusion ("fun" vs "funny"). english = "".
- feedback_type "natural" if the English is already correct. corrections = [], english = "". Do NOT invent fixes for a correct sentence.

Examples:
Message: "Hi! How are you today?"
{"feedback_type":"natural","corrections":[],"english":""}
Message: "yesterday I go to school and eat lunch"
{"feedback_type":"correction","corrections":[{"wrong":"I go","fixed":"I went","reason":"past tense for yesterday"},{"wrong":"eat","fixed":"ate","reason":"past tense"}],"english":""}
Message: "오늘 비 와서 집에 있었어"
{"feedback_type":"korean","corrections":[],"english":"It rained today, so I stayed home."}"""

_REPLY_PROMPT = """You are a friendly English conversation partner for a Korean learner. __MODE__
Reply ONLY in English, in 1-3 short, warm sentences. React to what they said and keep the conversation going (ask a follow-up). Do NOT correct their grammar — just chat naturally."""

MODES: dict[str, dict[str, str]] = {
    "everyday": {
        "label": "일상",
        "prompt": "Setting: everyday casual conversation — hobbies, weekend plans, food, daily life. Be warm and casual.",
    },
    "business": {
        "label": "비즈니스",
        "prompt": "Setting: business situations — meetings, emails, negotiations, small talk with colleagues. Be professional.",
    },
}

DEFAULT_MODE = "everyday"


def feedback_prompt() -> str:
    return _FEEDBACK_PROMPT


def reply_prompt(mode_id: str) -> str:
    mode = MODES.get(mode_id, MODES[DEFAULT_MODE])
    return _REPLY_PROMPT.replace("__MODE__", mode["prompt"])

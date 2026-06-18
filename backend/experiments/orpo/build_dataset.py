"""Build an ORPO preference dataset for the grammar-judgment task.

Each example is a (prompt, chosen, rejected) triple in TRL's conversational
preference format. The `rejected` answers encode the exact failure modes we
observed on gemma-4b — under-correction (real error -> "natural"),
over-correction (correct sentence -> invented fix), and wrong-target
correction (#4: until->by missed; #11: a natural sentence rewritten). Training
with ORPO pushes the weights toward `chosen` and away from `rejected`, which is
the lever prompting could not move.

Run:  python build_dataset.py   ->   writes preference.jsonl
"""

import json

SYSTEM = (
    "You check a Korean learner's English message and output JSON only with "
    "fields feedback_type ('correction'|'natural'|'korean'), corrections (list "
    "of {wrong, fixed, reason}), and english (the English version when the input "
    "is Korean, else \"\"). Use 'natural' when the English is already correct — "
    "never invent a fix. Use 'correction' only for real grammar errors."
)


def _j(feedback_type, corrections=None, english=""):
    return json.dumps(
        {"feedback_type": feedback_type, "corrections": corrections or [], "english": english},
        ensure_ascii=False,
    )


def _corr(wrong, fixed, reason):
    return {"wrong": wrong, "fixed": fixed, "reason": reason}


# (message, chosen_json, rejected_json)
PAIRS = [
    # --- real errors: chosen=fix, rejected=under-correction (missed) ---
    ("yesterday I eat a pizza with my family", _j("correction", [_corr("eat", "ate", "past tense")]), _j("natural")),
    ("She don't like apple", _j("correction", [_corr("don't", "doesn't", "subject-verb agreement")]), _j("natural")),
    ("He go to work every day", _j("correction", [_corr("go", "goes", "third person singular")]), _j("natural")),
    ("I am interesting in learning guitar", _j("correction", [_corr("interesting", "interested", "wrong adjective form")]), _j("natural")),
    ("I will send you the informations", _j("correction", [_corr("informations", "information", "uncountable noun")]), _j("natural")),
    ("Our company want to grow", _j("correction", [_corr("want", "wants", "subject-verb agreement")]), _j("natural")),
    ("I'm responsible to manage the team", _j("correction", [_corr("responsible to", "responsible for", "preposition")]), _j("natural")),
    ("I look forward to hear from you", _j("correction", [_corr("to hear", "hearing", "gerund after 'look forward to'")]), _j("natural")),
    ("What kind of music you like?", _j("correction", [_corr("you like", "do you like", "missing auxiliary")]), _j("natural")),
    ("Thank you, it was funny", _j("correction", [_corr("funny", "fun", "fun = enjoyable, funny = humorous")]), _j("natural")),
    # --- wrong-target: chosen=right fix, rejected=fixed the wrong thing (#4) ---
    ("We need to finish the report until Friday",
     _j("correction", [_corr("until Friday", "by Friday", "'by' for deadlines")]),
     _j("correction", [_corr("finish the report", "complete the report", "more natural")])),
    ("I want to discuss about the project",
     _j("correction", [_corr("discuss about", "discuss", "'discuss' takes no preposition")]),
     _j("correction", [_corr("the project", "the plan", "word choice")])),
    # --- correct sentences: chosen=natural, rejected=over-correction (#11) ---
    ("Hi! How are you today?", _j("natural"), _j("correction", [_corr("How are you today?", "How's it going?", "more casual")])),
    ("Let's discuss it in the next meeting, ok?", _j("natural"), _j("correction", [_corr("discuss it", "talk about it", "more natural")])),
    ("I had a great weekend with my friends.", _j("natural"), _j("correction", [_corr("great", "wonderful", "stronger word")])),
    ("What time should we meet tomorrow?", _j("natural"), _j("correction", [_corr("meet", "get together", "more natural")])),
    ("Thank you so much for your help.", _j("natural"), _j("correction", [_corr("so much", "very much", "more formal")])),
    ("Can you recommend me a good book?", _j("natural"), _j("correction", [_corr("recommend me", "recommend to me", "preposition")])),
    # --- korean: chosen=korean+translation, rejected=correction ---
    ("어제 친구랑 카페 갔어", _j("korean", english="I went to a cafe with my friend yesterday."), _j("correction", [_corr("친구랑", "with a friend", "translation")])),
    ("이 단어 무슨 뜻이야?", _j("korean", english="What does this word mean?"), _j("natural")),
    ("주말에 뭐 했어?", _j("korean", english="What did you do over the weekend?"), _j("correction", [_corr("주말에", "on the weekend", "translation")])),
]


def main():
    with open("preference.jsonl", "w", encoding="utf-8") as f:
        for message, chosen, rejected in PAIRS:
            row = {
                "prompt": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": message},
                ],
                "chosen": [{"role": "assistant", "content": chosen}],
                "rejected": [{"role": "assistant", "content": rejected}],
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote preference.jsonl ({len(PAIRS)} pairs)")


if __name__ == "__main__":
    main()

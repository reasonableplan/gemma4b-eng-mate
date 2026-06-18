"""DSPy auto-optimization of the correction task on local gemma.

Compares a zero-shot baseline vs a BootstrapFewShot-optimized program on a
labeled dev set. The metric scores the exact failure modes we hit by hand:
over-correction (natural -> flagged) and under-correction (error -> 'natural').

Run from backend/:  ./.venv/Scripts/python.exe experiments/dspy_optimize.py
"""

from typing import Literal

import dspy
from dspy.evaluate import Evaluate
from dspy.teleprompt import BootstrapFewShot

lm = dspy.LM("ollama_chat/gemma3:4b", api_base="http://localhost:11434", api_key="", temperature=0.2, max_tokens=400)
dspy.configure(lm=lm)


class Correct(dspy.Signature):
    """You help a Korean person learn English. Look at their message.
    If it contains Korean, feedback_type='korean'. If the English has a real
    grammar mistake, feedback_type='correction' and put the fix in `correction`.
    If the English is already correct, feedback_type='natural' (do NOT invent a
    fix). Then write a short friendly reply."""

    message: str = dspy.InputField()
    feedback_type: Literal["correction", "natural", "korean"] = dspy.OutputField()
    correction: str = dspy.OutputField(desc="the fix like 'eat -> ate'; empty if not a correction")
    reply: str = dspy.OutputField(desc="1-2 sentence friendly reply")


def _ex(message, ftype, key=""):
    return dspy.Example(message=message, feedback_type=ftype, key=key).with_inputs("message")


DATA = [
    _ex("yesterday I eat a pizza with my family", "correction", "ate"),
    _ex("What kind of music you like?", "correction", "do"),
    _ex("I want to discuss about the project timeline", "correction", "discuss"),
    _ex("We need to finish the report until Friday", "correction", "by"),
    _ex("Can you make a meeting with the client tomorrow?", "correction", ""),
    _ex("I will send you the informations by email", "correction", "information"),
    _ex("Our company want to expand to oversea market", "correction", "wants"),
    _ex("I'm responsible to manage the sales team", "correction", "for"),
    _ex("I look forward to hear from you", "correction", "hearing"),
    _ex("She don't like apple", "correction", "doesn't"),
    _ex("I am interesting in learning guitar", "correction", "interested"),
    _ex("He go to work every day", "correction", "goes"),
    _ex("Hi! How are you today?", "natural"),
    _ex("Let's discuss it in the next meeting, ok?", "natural"),
    _ex("I had a great weekend with my friends.", "natural"),
    _ex("What time should we meet tomorrow?", "natural"),
    _ex("Thank you so much for your help.", "natural"),
    _ex("어제 친구랑 카페 갔어", "korean"),
    _ex("이 단어 무슨 뜻이야?", "korean"),
]

# Interleave so train/dev both cover all three types.
trainset = DATA[0:9] + DATA[12:15] + [DATA[17]]   # 9 correction-ish + 3 natural + 1 korean
devset = DATA[9:12] + DATA[15:17] + [DATA[18]]    # 3 correction + 2 natural + 1 korean


def metric(example, pred, trace=None):
    if pred.feedback_type != example.feedback_type:
        return 0.0  # wrong category = over- or under-correction
    if example.feedback_type == "correction" and example.key:
        return 1.0 if example.key.lower() in (pred.correction or "").lower() else 0.5
    return 1.0


def main():
    student = dspy.Predict(Correct)
    evaluator = Evaluate(devset=devset, metric=metric, num_threads=1, display_progress=True)

    print("=== BASELINE (zero-shot) ===", flush=True)
    base = evaluator(student)
    print("baseline score:", base, flush=True)

    print("\n=== OPTIMIZING (BootstrapFewShot) ===", flush=True)
    opt = BootstrapFewShot(metric=metric, max_bootstrapped_demos=3, max_labeled_demos=3)
    compiled = opt.compile(student, trainset=trainset)

    print("\n=== OPTIMIZED ===", flush=True)
    tuned = evaluator(compiled)
    print("optimized score:", tuned, flush=True)

    print(f"\n=== RESULT: baseline {base.score}%  ->  optimized {tuned.score}% ===", flush=True)

    print("\n=== chosen few-shot demos ===", flush=True)
    for d in compiled.demos:
        m = d.get("message", "") if isinstance(d, dict) else getattr(d, "message", "")
        ft = d.get("feedback_type", "") if isinstance(d, dict) else getattr(d, "feedback_type", "")
        co = d.get("correction", "") if isinstance(d, dict) else getattr(d, "correction", "")
        print(f"  [{ft}] {m[:55]} -> {str(co)[:40]}", flush=True)

    compiled.save("experiments/compiled_correct.json")

    print("\n=== OPTIMIZED PROMPT (full, as sent to gemma) ===", flush=True)
    compiled(message="He go to work every day")
    dspy.inspect_history(n=1)


if __name__ == "__main__":
    main()

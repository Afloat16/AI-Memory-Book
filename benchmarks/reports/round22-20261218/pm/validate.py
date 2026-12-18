"""Measure a preselected, user-disjoint development cohort only."""
import ast
import gzip
import hashlib
from itertools import permutations
import json
from pathlib import Path

from client_factory import iter_batches
from utils.prompts import CONTEXT_TEMPLATE, PM_ANSWER_PROMPT
from benchmarks.thread_context import build_context

from choice import Reader, ROOT, parse
from training import rows


def summarize(flags):
    return dict(correct=sum(flags), total=len(flags), percent=round(100 * sum(flags) / len(flags), 6))


def context(link, question):
    path = ROOT / "history" / (Path(link).name + ".gz")
    with gzip.open(path, "rt", encoding="utf8") as f:
        messages = json.load(f)["chat_history"]
    sessions = []
    for chunk in iter_batches(messages):
        turns = [
            dict(role=m["role"], content=m["content"])
            for m in chunk if m["role"] != "system" and m["content"].strip()
        ]
        if turns:
            sessions.append(turns)
    return build_context(question, sessions, [""] * len(sessions))


def render(q, options, history):
    text = "\n".join(json.dumps(item, separators=(",", ":"), ensure_ascii=False) for item in history)
    formatted = "\n".join(f"({label}) {v}" for label, v in zip("abcd", options, strict=True))
    return PM_ANSWER_PROMPT.format(context=CONTEXT_TEMPLATE.format(memories=text), question=q, options=formatted)


def prediction(reader, q, choices, history):
    prompt = render(q, choices, history)
    if parse(prompt) != (q, choices, history):
        raise ValueError("prompt mismatch")
    label = reader.answer(prompt)[-2]
    return choices["abcd".index(label)]


def main():
    reader = Reader()
    with_history, without_history, changed = [], [], 0
    for row in rows("val"):
        if int(row["persona_id"]) % 10 != 0:
            continue
        q = ast.literal_eval(row["user_query"])["content"]
        source = context(row["chat_history_32k_link"], q)
        gold = row["correct_answer"]
        choices = sorted([gold] + json.loads(row["incorrect_answers"]),
                         key=lambda s: hashlib.sha256(s.encode()).digest())
        answer = prediction(reader, q, choices, source)
        prior = prediction(reader, q, choices, [])
        if len(with_history) < 8:
            for order in permutations(choices):
                if prediction(reader, q, list(order), source) != answer:
                    raise ValueError("content selection depended on label order")
        changed += int(prior != answer)
        with_history.append(answer == gold)
        without_history.append(prior == gold)
    report = dict(with_history=summarize(with_history), without_history=summarize(without_history),
                  changed=changed, permutation_tests=8 * 24)
    print(report)
    (ROOT / "validation.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()

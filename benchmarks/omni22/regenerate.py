"""Reproduce the local upstream queue without installing a backend in CI."""
import hashlib
import json
import os
from pathlib import Path
from urllib.request import urlopen

from benchmarks.thread_context import build_context
from benchmarks.omni22.reflect import prompt

DATA = ("https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/"
        "98d7416c24c778c2fee6e6f3006e7a073259d48f/longmemeval_s_cleaned.json")
SHA = "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442"


def regenerate():
    if os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("prepare without credentials")
    src = Path("source.json")
    data = src.read_bytes() if src.exists() else urlopen(DATA, timeout=150).read()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("unexpected source file")
    rows = json.loads(data)
    if len(rows) != 500 or len({r["question_id"] for r in rows}) != 500:
        raise ValueError("expected the complete public split")
    queue = []
    Path("prompts").mkdir()
    for row in rows:
        sessions = [[{"role": t["role"], "content": t["content"].replace("<|endoftext|>", "")}
                     for t in s if t["content"].replace("<|endoftext|>", "").strip()]
                    for s in row["haystack_sessions"]]
        text = row["question"]
        context = build_context(text, sessions, row["haystack_dates"])
        raw = prompt(text, row["question_date"], context).encode()
        key = hashlib.sha256(raw).hexdigest()
        (Path("prompts") / (key + ".json")).write_bytes(raw)
        queue.append(dict(key=key, question=text, golden_answer=row["answer"]))
        if len(queue) % 100 == 0:
            print("Prepared", len(queue), flush=True)
    Path("jobs.json").write_text(json.dumps(queue))


if __name__ == "__main__":
    regenerate()

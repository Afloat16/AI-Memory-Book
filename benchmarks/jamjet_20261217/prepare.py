"""Build all public histories without credentials. Do not inspect QA outcomes here."""
from pathlib import Path
import hashlib
import json
import os
from urllib.request import urlopen

from jam_context import build_context
import official_mini

DATA = ("https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/"
        "98d7416c24c778c2fee6e6f3006e7a073259d48f/longmemeval_s_cleaned.json")
SHA = "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442"
HERE = Path(__file__).resolve().parent


def public(url, path, digest):
    data = path.read_bytes() if path.exists() else urlopen(url, timeout=150).read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("unrecognized public input")
    if not path.exists():
        path.write_bytes(data)
    return data


def serialize(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def history(row):
    sessions = [[{"role": t["role"], "content": t["content"]} for t in s]
                for s in row["haystack_sessions"]]
    turns = build_context(row["question"], sessions, row["haystack_dates"])
    if not turns or len(serialize(turns).encode()) > 58000:
        raise ValueError("empty or oversized context")
    return serialize({"history": turns, "date_of_question": row["question_date"],
                      "question": row["question"]})


def main():
    if os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("prepare without credentials")
    public(official_mini.URL, HERE / "evaluate_qa.py", official_mini.SHA256)
    data = json.loads(public(DATA, Path("source.json"), SHA))
    if len(data) != 500 or len({q["question_id"] for q in data}) != 500:
        raise ValueError("expected 500 distinct items")
    with open("inputs.jsonl", "x") as out, open("references.jsonl", "x") as refs:
        for i, row in enumerate(data):
            out.write(history(row) + "\n")
            refs.write(serialize({k: row[k] for k in
                                  ("question_id", "question_type", "answer", "question")}) + "\n")
            if i % 100 == 99:
                print("Prepared", i + 1, flush=True)
    for name in ("source.json", "inputs.jsonl", "references.jsonl"):
        b = Path(name).read_bytes()
        print(name, len(b), hashlib.sha256(b).hexdigest())


if __name__ == "__main__":
    main()

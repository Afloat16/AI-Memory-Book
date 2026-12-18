"""Compare reference renderers without scoring or consuming answer labels.

Pass the pinned ADEBench root as argument and include its directory and
the pinned product's src in PYTHONPATH. Does not contact external APIs.
"""
from pathlib import Path
import json
import sys

from adebench.ai_memory_book import DEFAULT_PROJECT
from examples.ai_memory_book_import import load_catalog

OPTIONS = dict(current=True, compact=True, limit=5, budget_chars=2400)


def prompts(path):
    for row in json.loads(path.read_bytes()):
        yield row if isinstance(row, str) else row["question"]


def strip(row, *keys):
    return {k:v for k, v in row.items() if k not in keys}


def compare(book, prompt):
    old = book.recall(prompt, **OPTIONS)
    new = book.recall(prompt, short_refs=True, **OPTIONS)
    outside = ("context", "results", "context_chars", "citations")
    assert strip(old, *outside) == strip(new, *outside)
    assert "citations" not in old
    assert len(new["results"]) == len(new["citations"])
    for response in (old, new):
        assert len(response["context"]) == response["context_chars"] <= OPTIONS["budget_chars"]
    for i, (left, right) in enumerate(zip(old["results"], new["results"], strict=True)):
        assert strip(left, "display_text") == strip(right, "display_text", "citation")
        label = right["citation"]
        meta = new["citations"][label]
        assert meta["result_index"] == i
        assert meta["id"] == left["id"]
        assert meta["project"] == DEFAULT_PROJECT
        assert meta["source_date"] == left["source_date"]
        assert meta["session_id"] == left["source_refs"][0]["session_id"]
        assert new["context"][meta["start"]:meta["end"]] == left["text"]
        assert right["display_text"] == f"[{label} {left['source_date'] or 'undated'}] {left['text']}"
    return len(new["citations"]), old["context_chars"], new["context_chars"]


def check(path):
    result = {}
    with load_catalog(path / "world.json", DEFAULT_PROJECT) as book:
        before = book.records()
        for part in ("questions", "abstention"):
            trials = [compare(book, q) for q in prompts(path / "cases" / f"{part}.json")]
            result[part] = {
                "prompts": len(trials),
                "verified_references": sum(row[0] for row in trials),
                "default_context_chars": sum(row[1] for row in trials),
                "short_context_chars": sum(row[2] for row in trials),
            }
        assert before == book.records()
    return result


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O so assertions are active.")
    report = {"options": OPTIONS}
    for name in ("quick", "public2"):
        report[name] = check(Path(sys.argv[1]) / "sets" / name)
    print(json.dumps(report, indent=2))

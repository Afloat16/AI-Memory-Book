"""Local paired comparison. The control varies only the selection step."""
import argparse
import json
from pathlib import Path

from benchd_harness.benchmarks import get_benchmark
from benchd_harness.runner import BenchmarkRunner
from benchd_harness.signing.local import verify_signature
from memory_book._text_backend import BACKEND_NAME
from benchmarks.benchd_run import BookAdapter, BENCHMARKS, audit


class TopOne(BookAdapter):
    version = "control.top1"

    def recall(self, query):
        native = self.book.recall(query, project="notes", use_cache=False,
                                  temporal="relevance")
        hits = native["results"]
        return hits[0]["text"].removeprefix("USER: ") if hits else "I don't know."


def compare(slug):
    path, = (Path(__file__).parent / slug).glob("*/manifest.signed.json")
    audit(path, slug)
    stored = json.loads(path.read_text(encoding="utf8"))["manifest"]["traces"]
    # Neither arm receives the stored outputs. Both use clean databases.
    arms = []
    for adapter in (TopOne(), BookAdapter()):
        signed = BenchmarkRunner(adapter, get_benchmark(slug), use_llm_judge=False).run()
        if not verify_signature(signed.to_dict()):
            raise ValueError("invalid local signature")
        arms.append(signed.manifest["traces"])
    rows = []
    for control, candidate, previous in zip(*arms, stored, strict=True):
        for key in ("question_id", "query", "ingest_history", "expected_answer"):
            if control[key] != candidate[key] or candidate[key] != previous[key]:
                raise ValueError("unequal inputs")
        if any(row["status"] != "scored" or row["raw_recall"].startswith("[ADAPTER ERROR]")
               for row in (control, candidate)):
            raise ValueError("incomplete result")
        for key in ("raw_recall", "score", "scored_correct"):
            if candidate[key] != previous[key]:
                raise ValueError("non-reproducible treatment")
        rows.append({"id": control["question_id"], "top1": control["raw_recall"],
                     "top1_pass": control["scored_correct"], "notes_pass": candidate["scored_correct"]})
    return {"top1": sum(r["top1_pass"] for r in rows),
            "notes": sum(r["notes_pass"] for r in rows),
            "lost": [r["id"] for r in rows if r["top1_pass"] and not r["notes_pass"]],
            "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = {"backend": BACKEND_NAME, "paired": {slug: compare(slug) for slug in BENCHMARKS}}
    with args.output.open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")

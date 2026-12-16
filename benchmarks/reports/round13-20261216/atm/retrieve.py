"""Read only unlabelled source and question strings. Output integer offsets."""

import json
import sys

from calendar_rank import prefer_calendar

from benchmarks.lmeb_search import BookSearch


def rank(texts, questions):
    if any(type(text) is not str for text in texts + questions):
        raise TypeError("only strings are permitted")
    options = {
        "task_metadata": None,
        "hf_split": "local",
        "hf_subset": "default",
        "encode_kwargs": {},
    }
    model = BookSearch()
    try:
        model.index(
            ({"id": i, "text": text} for i, text in enumerate(texts)), **options
        )
        if len(model.ids) != len(texts):
            raise ValueError("unexpected skipped documents")
        print("indexed", len(model.ids), file=sys.stderr, flush=True)
        rows = []
        for q in questions:
            # Retrieve beyond ten for the official secondary recall@gt.
            result = model.search([{"id": 0, "text": q}], top_k=50, **options)[0]
            rows.append(list(result))
            if len(rows) % 100 == 0:
                print("ranked", len(rows), file=sys.stderr, flush=True)
        print("ranked all", len(rows), file=sys.stderr, flush=True)
        return rows, prefer_calendar(texts, questions, rows)
    finally:
        model.close()


if __name__ == "__main__":
    json.dump(rank(*json.load(sys.stdin)), sys.stdout)

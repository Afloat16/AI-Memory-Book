"""Compare a fresh local AMB run to the public gzip without revealing any rows."""
import gzip
import hashlib
import json
from pathlib import Path
import sys


def compare(submission, replay):
    src = Path(submission).read_bytes()
    if hashlib.sha256(src).hexdigest() != "17223d28279162e78be1b3ff0e0dc06b0569da19c696027f2fe2d4f87c0aa9f8":
        raise ValueError("wrong reference")
    ref = json.loads(gzip.decompress(src))
    trial = json.loads(Path(replay).read_bytes())
    for key in ("dataset", "split", "oracle", "total_queries", "ingested_docs",
                "mode", "memory_provider", "score_type", "accuracy", "correct"):
        if ref[key] != trial[key]:
            raise ValueError("mismatched run metadata")
    if len(trial["results"]) != 776:
        raise ValueError("incomplete run")
    h = hashlib.sha256()
    for left, right in zip(ref["results"], trial["results"], strict=True):
        for row in (left, right):
            row.pop("retrieve_time_ms")
            if row.pop("raw_response", None) is not None:
                raise ValueError("unexpected model output")
        if left != right:
            raise ValueError("changed retrieval, rationale or score")
        h.update(json.dumps(right, sort_keys=True, ensure_ascii=False).encode() + b"\n")
    return dict(rows=776, accuracy=trial["accuracy"], nonzero=trial["correct"],
                normalized_sha256=h.hexdigest())


if __name__ == "__main__":
    print(json.dumps(compare(*sys.argv[1:]), indent=2))

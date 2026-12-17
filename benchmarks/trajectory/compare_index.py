"""Measure explicit step coverage, without using any reference answers."""
import hashlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

from memory_book.trajectory import Step, TrajectoryIndex, trajectory_evidence

SOURCE = "45c36052e1520d87ad9de4114f71c9df42d4aac9cf158c0c353e800b653d65ff"


def run(path):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE:
        raise ValueError("unexpected release")
    totals = {}
    for line in data.splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        domain = row["domain"].upper()
        steps = [Step(str(t["action"] or ""), str(t["observation"] or ""))
                 for t in row["trajectory"]]
        queries = [q["question"] for q in row["qa_pairs"]]
        for mode in ("single", "reused"):
            c = totals.setdefault(domain, {}).setdefault(mode, Counter())
            start = time.perf_counter()
            index = TrajectoryIndex(steps) if mode == "reused" else None
            try:
                for i in (0, 6):
                    batch = queries[i:i+6]
                    options = {"max_bytes": 32000}
                    result = (index.search(batch, **options) if index else
                              trajectory_evidence(steps, batch, **options))
                    assert len(result.text.encode()) <= 32000
                    c["windows"] += 1
                    c["bytes"] += len(result.text.encode())
                    missing = set(result.abbreviated + result.omitted)
                    repeats = dict(result.repeats)
                    partial = {n for n, j in missing if j >= 0}
                    for q in batch:
                        for number in re.findall(r"\b(?:step|turn)\s+#?(\d+)\b", q, re.I):
                            n = int(number)
                            if n >= len(steps):
                                continue
                            c["mentions"] += 1
                            action = (n, -1) not in missing
                            c["action"] += action
                            c["both"] += action and n not in partial and repeats.get(n, n) not in partial
            finally:
                if index:
                    index.close()
            c["seconds"] += time.perf_counter() - start
    return totals


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), indent=2))

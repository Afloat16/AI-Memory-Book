"""Offline replay of the public evidence windows. No model or API required."""
import hashlib
import json
import sys
from pathlib import Path

from memory_book.trajectory import Step, trajectory_evidence

SOURCE = "45c36052e1520d87ad9de4114f71c9df42d4aac9cf158c0c353e800b653d65ff"
EXPECTED = "118a2d5e8c3ad9e65a5d431f74803e36396779cf0a7c02b371e7c2405fd94e14"


def main(path):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE:
        raise ValueError("unexpected public dataset")
    digest = hashlib.sha256()
    count = 0
    for line in data.splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        steps = [Step(str(t["action"] or ""), str(t["observation"] or ""))
                 for t in row["trajectory"]]
        questions = [q["question"] for q in row["qa_pairs"]]
        for start in range(0, len(questions), 6):
            evidence = trajectory_evidence(steps, questions[start:start + 6])
            digest.update(evidence.text.encode() + b"\0")
            count += 1
    print(count, digest.hexdigest())
    if count != 416 or digest.hexdigest() != EXPECTED:
        raise ValueError("window mismatch")


if __name__ == "__main__":
    main(sys.argv[1])

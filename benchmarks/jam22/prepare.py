"""Grade one frozen 500-answer archive with the original short-answer judge."""
import hashlib
import json
from pathlib import Path
import sys

from official_mini import load_prompt, payload


def queue(data, answers, judge):
    if hashlib.sha256(data).hexdigest() != "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442":
        raise ValueError("unknown source")
    if hashlib.sha256(answers).hexdigest() != "1f48c31698d6e6b7fc4876b28ef90446332978e5d6513b321230939b6b010864":
        raise ValueError("unexpected prediction archive")
    fn = load_prompt(judge)
    rows = json.loads(data)
    results = json.loads(answers)
    if len(rows) != len(results) or len(rows) != 500:
        raise ValueError("missing data")
    return "".join(json.dumps(payload(fn, r, p["answer"]), ensure_ascii=False) + "\n"
                   for r, p in zip(rows, results)).encode()


if __name__ == "__main__":
    raw = queue(Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]).read_bytes(), sys.argv[3])
    print(len(raw), hashlib.sha256(raw).hexdigest())
    Path("judge.jsonl").write_bytes(raw)

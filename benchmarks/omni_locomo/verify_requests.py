"""Audit both stages against a private receipt without contacting any model."""
import json
import os
from pathlib import Path
import sys

import paid


def require(value, reason):
    if not value:
        raise ValueError(reason)


def verify(records):
    jobs, template, prompts = paid.load()
    require(len(records) == len(jobs) == len(prompts) == 1540, "missing receipts")
    instructions = (Path(paid.__file__).parent / "reader.txt").read_bytes()
    require(paid.sha(instructions) == "a6a163ae833f81792ad418208cdf4a0ab6add8ec9151d0cbe59520f189f2f56a",
            "instruction digest")
    for i, (row, job, text) in enumerate(zip(records, jobs, prompts, strict=True)):
        require(row["index"] == i and row["key"] == job["key"], "wrong row")
        req = paid.reader(text)
        require(req["input"] == text and req["instructions"].encode() == instructions, "reader input")
        require(row["request"] == paid.sha(paid.compact(req)), "reader digest")
        require(row["judge"] == paid.JUDGE, "judge revision")
        grade = paid.judge(job, template, row["answer"])
        require(row["judge_request"] == paid.sha(paid.compact(grade)), "judge digest")
    return len(records)


if __name__ == "__main__":
    require(not os.getenv("OPENAI_API_KEY") and not os.getenv("OPENROUTER_API_KEY"),
            "verify with credentials unset")
    print("Verified answer and judgment pairs", verify(json.loads(Path(sys.argv[1]).read_bytes())))

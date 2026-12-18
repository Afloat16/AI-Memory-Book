"""Check request digests against the private queue. Never invokes transport."""
import json
import os
from pathlib import Path
import sys

import paid


def check(value, reason):
    if not value:
        raise ValueError(reason)


def verify(rows):
    jobs, template, inputs = paid.load()
    check(len(rows) == len(jobs) == len(inputs) == 3467, "incomplete output")
    for i, (row, job, text) in enumerate(zip(rows, jobs, inputs, strict=True)):
        check(row["index"] == i and row["key"] == job["key"], "wrong order")
        check(row["request"] == paid.sha(paid.compact(paid.reader(text))), "reader request")
        check(row["judge"] == paid.JUDGE, "unexpected judge revision")
        request = paid.judge(job, template, row["answer"])
        check(row["judge_request"] == paid.sha(paid.compact(request)), "judge request")
    return len(rows)


if __name__ == "__main__":
    check(not os.getenv("OPENAI_API_KEY") and not os.getenv("OPENROUTER_API_KEY"),
          "verify without credentials")
    print("Verified paired requests", verify(json.loads(Path(sys.argv[1]).read_bytes())))

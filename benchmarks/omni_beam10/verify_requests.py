"""Offline audit of per-request hashes against private reader and grading queues.

Run from the parent directory of wide using the same paid.py as the
one-shot run. This does not invoke the transport or require credentials.
"""

import json
import os
from pathlib import Path
import sys

import paid


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def verify(rows):
    jobs, template, inputs = paid.load()
    check(len(rows) == len(jobs) == len(inputs) == 200, "incomplete output")
    n = 0
    for i, (row, job, text) in enumerate(zip(rows, jobs, inputs, strict=True)):
        check(row["index"] == i and row["key"] == job["key"], "unexpected reader order")
        limit = 2600 if i < 20 and i not in (4, 5) else 12288
        check(row["request"] == paid.sha(paid.compact(paid.reader(text, limit))), "reader request")
        check(row["judge"] == paid.JUDGE, "incorrect judge version")
        requests = paid.judge(job, template, row["answer"])
        check(len(requests) == len(row["verdict"]), "incomplete verdicts")
        check(row["judge_request"] == [paid.sha(paid.compact(x)) for x in requests], "judge request")
        n += len(requests)
    check(n == 419, "expected 419 judge calls")
    return len(rows), n


if __name__ == "__main__":
    check(not os.getenv("OPENAI_API_KEY") and not os.getenv("OPENROUTER_API_KEY"),
          "verify without credentials")
    print("Verified reader and judge requests", verify(json.loads(Path(sys.argv[1]).read_bytes())))

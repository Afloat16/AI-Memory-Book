"""Join two privately held checkpoints using only their committed positions.

Usage from a checkout of the initial branch with the regenerated wide/ queue
and benchmarks/omni_beam on PYTHONPATH:
python -B complete.py graded.json adjudications.json results.json
"""
import json
from pathlib import Path
import sys
import paid


def merge(previous, adjudications):
    if paid.sha(previous) != "4419bc51c938bc570c9054c89b70c0872208c0e76d5c5ef39df8228cc76403b3":
        raise ValueError("previous digest")
    records = json.loads(previous)
    jobs, template, prompts = paid.load()
    queue = []
    fields = ("index", "key", "answer", "request", "reader", "input", "output")
    answers = [{k: row[k] for k in fields} for row in records]
    if paid.sha(paid.compact(answers)) != "c7a7e885bedd38247ad30caf196899e278e5a6ccaa670b0894a8eefdf1c5780e":
        raise ValueError("reader digest")
    for i, (row, job, text) in enumerate(zip(records, jobs, prompts, strict=True)):
        if row["request"] != paid.sha(paid.compact(paid.reader(text))):
            raise ValueError("answer request")
        tests = paid.judge(job, template, row["answer"])
        if "verdict" in row:
            if row["judge_request"] != [paid.sha(paid.compact(req)) for req in tests]:
                raise ValueError("judgment request")
            continue
        queue.extend([i, j, req] for j, req in enumerate(tests))
        row.update(judge=paid.JUDGE, verdict=[], judge_request=[], judge_input=0, judge_output=0)
    if paid.sha(paid.compact(queue)) != "60628c399785a14d27f5f15655791503a5dd9ff1b768332c09b6c702d4c1f06e":
        raise ValueError("recovery subset")
    for (i,j,req), (idx,part,label,a,b,digest) in zip(queue, json.loads(adjudications), strict=True):
        row = records[i]
        if idx != i or part != j or j != len(row["verdict"]) or paid.sha(paid.compact(req)) != digest:
            raise ValueError("positions or request digest")
        row["verdict"].append(label)
        row["judge_request"].append(digest)
        row["judge_input"] += a
        row["judge_output"] += b
    return paid.compact(records)


if __name__ == "__main__":
    prior, fill, target = map(Path, sys.argv[1:])
    result = merge(prior.read_bytes(), fill.read_bytes())
    with target.open("xb") as handle:
        handle.write(result)
    print(paid.sha(result))

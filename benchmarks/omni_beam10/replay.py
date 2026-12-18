"""Offline replay through OmniMemEval BEAM's unmodified grader and metric."""

import asyncio
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

from beam import beam_common, beam_eval, beam_metric
from benchmarks.omni_beam10.regenerate import BOUND

JUDGE = "gpt-4o-mini-2024-07-18"
USAGE = ("input", "output", "judge_input", "judge_output")
PINS = {
    "beam/beam_eval.py": "20bfbb347c1be62fdc798046cfc2fca2237d6af34d62179673aa15d4e8d83c4e",
    "beam/beam_metric.py": "a726a2046206456bac55683e8eb70695b8a4490b7c3bf6dde14742d76eaefd3d",
    "beam/beam_common.py": "3bf92b1e9e9ba8dafafb5d6f9dbb210d559f447513d63241293605b34b4d4fbd",
    "utils/prompts.py": "0e0eadc6a476a89f8d5f8b60e37a0139585b998e228152e66a95109bedb71bbe",
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def compact(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode()


def digest(data):
    return sha256(data).hexdigest()


def judge_messages(job, template, answer):
    common = dict(question=job["question"], response=answer)
    if job["category"] == "event_ordering":
        listing = "\n".join(f"{i+1}. {s}" for i, s in enumerate(job["rubric"]))
        prompts = [template["ordering"].format(reference_ordering=listing, **common)]
    else:
        prompts = [template["user"].format(rubric_item=item, **common) for item in job["rubric"]]
    return [[{"role": "system", "content": template["system"]},
             {"role": "user", "content": prompt}] for prompt in prompts]


async def grade_one(job, template, row):
    answer = row["answer"]
    check(isinstance(answer, str) and answer.strip() and answer != "pending", "missing answer")
    check(all(type(row[k]) is int and row[k] >= 0 for k in USAGE), "invalid token count")
    expected = judge_messages(job, template, answer)
    verdicts = row["verdict"]
    check(isinstance(verdicts, list) and len(verdicts) == len(expected) > 0, "verdict count")
    check(all(isinstance(v, str) and v.strip() for v in verdicts), "empty verdict")
    if "judge_request" in row:
        check(isinstance(row["judge_request"], list) and len(row["judge_request"]) == len(expected),
              "judge request count")
        check(all(isinstance(h, str) and len(h) == 64 for h in row["judge_request"]),
              "malformed judge request digest")
    calls = 0

    async def create(*, model, messages, temperature):
        nonlocal calls
        check(calls < len(expected) and model == JUDGE and temperature == 0
              and messages == expected[calls], "unexpected judge request or order")
        verdict = verdicts[calls]
        calls += 1
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=verdict))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    response = dict(key=job["key"], conv_id=job["group"], question_idx=job["index"] % 20,
                    dimension=job["category"], scale="10m", question=job["question"],
                    answer=answer, rubric=job["rubric"], status="success")
    grade = await beam_eval.process_response(response, client, JUDGE, 1, asyncio.Semaphore(1))
    check(calls == len(expected), "missing judge requests")
    valid, _ = beam_common.grade_complete(grade, response, num_runs=1)
    check(valid and grade["status"] == "success", "incomplete grade")
    check(0 <= grade["nugget_score"] <= 1, "out-of-range grade")
    audit = dict(index=job["index"], key=job["key"], group=job["group"], category=job["category"],
                 answer_sha256=digest(answer.encode()), verdict_sha256=[digest(v.encode()) for v in verdicts],
                 nugget_score=grade["nugget_score"], rubric_count=len(job["rubric"]),
                 method=grade["scoring_method"], **{k: row[k] for k in USAGE})
    if grade["scoring_method"] == "kendall_tau_b":
        audit["positions"] = grade["run_positions"][0]
        found = [(i, pos) for i, pos in enumerate(audit["positions"]) if pos > 0]
        audit["ordering_coverage"] = len(found) / len(job["rubric"])
        audit["tau_b"] = (beam_eval._kendall_tau_b([i for i, _ in found], [p for _, p in found])
                          if len(found) >= 2 else None)
        reasons = grade["run_reasons"]
    else:
        items = grade["rubric_item_scores"]
        audit["item_scores"] = [item["item_score"] for item in items]
        reasons = [item["run_reasons"][0] for item in items]
    # Preserve upstream zero scores for parse failures and disclose their count.
    audit["parse_failures"] = sum(str(reason).startswith("Failed to parse") for reason in reasons)
    return grade, audit


async def replay(jobs, template, outputs):
    root = Path(beam_eval.__file__).resolve().parents[1]
    for name, expected in PINS.items():
        check(digest((root / name).read_bytes()) == expected, f"upstream mismatch in {name}")
    check(len(jobs) == len(outputs) == 200, "incomplete run")
    check(digest(compact([jobs, template])) == BOUND, "unrecognized queue or template")
    records = defaultdict(list)
    audit = []
    for i, (job, row) in enumerate(zip(jobs, outputs, strict=True)):
        check(job["index"] == i and row["key"] == job["key"], "result order mismatch")
        grade, item = await grade_one(job, template, row)
        records[str(job["group"])].append(grade)
        audit.append(item)
    judges = sum(len(item["verdict_sha256"]) for item in audit)
    check(judges == 419, "unexpected judge count")
    metrics = beam_metric.calculate_scores(records)
    check(metrics["overall"]["total_questions"] == 200, "wrong denominator")
    buckets = Counter(item["category"] for item in audit)
    check(set(metrics["per_dimension"]) == set(buckets), "missing dimensions")
    for dim in [None, *buckets]:
        rows = [r["nugget_score"] for r in audit if dim is None or r["category"] == dim]
        official = metrics["overall"] if dim is None else metrics["per_dimension"][dim]
        if dim is not None:
            check(official["count"] == len(rows), "dimension count")
        check(abs(math.fsum(rows) / len(rows) - official["nugget_score_mean"]) < 1e-12,
              "inconsistent aggregate")
    return dict(overall=metrics["overall"], per_dimension=metrics["per_dimension"],
                reader_calls=len(audit), judge_calls=judges,
                tokens={k: sum(row[k] for row in audit) for k in USAGE},
                parse_failures=sum(item["parse_failures"] for item in audit), records=audit)


def main():
    queue, path, target = map(Path, sys.argv[1:])
    jobs = json.loads((queue / "private_jobs.json").read_bytes())
    template = json.loads((queue / "template.json").read_bytes())
    for i, job in enumerate(jobs):
        check(digest((queue / "prompts" / f"{i:04d}.txt").read_bytes()) == job["key"],
              "reader prompt hash")
    result = asyncio.run(replay(jobs, template, json.loads(path.read_bytes())))
    with target.open("xb") as out:
        out.write(compact(result))
    print({k: result[k] for k in ("overall", "reader_calls", "judge_calls", "parse_failures")})


if __name__ == "__main__":
    main()

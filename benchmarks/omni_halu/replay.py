"""Regrade archived HaluMem verdicts with the upstream grader and metric."""
import ast
import asyncio
from collections import Counter
from contextlib import chdir, redirect_stdout
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from pydantic import BaseModel, Field
from benchmarks.omni_halu.fetch import compact
from benchmarks.omni_halu.regenerate import BOUND
from halumem import hm_metric
from utils.prompts import JUDGE_SYSTEM_PROMPT, HM_JUDGE_PROMPT

JUDGE = "gpt-4o-mini-2024-07-18"
USAGE = ["input", "output", "judge_input", "judge_output"]
PINS = {
    "halumem/hm_eval.py": "962762b241719e0808542a72820b54d30fc3c31e348b893442d137b2bc0c88fe",
    "halumem/hm_metric.py": "3d534775eb02d187db1b22575eaffd3230d860de14e60bcede4783d4dfc99202",
    "halumem/hm_common.py": "d5cbc9d9187293ad234c47c0e41a6ddfbc03c359acabd6c280999ff4a5fefcbf",
    "utils/nlp_metrics.py": "051d28e728724685c06f88974e6bf21fd8e8d3d3b3282e5d3812da9a21ecdbc4",
    "utils/prompts.py": "0e0eadc6a476a89f8d5f8b60e37a0139585b998e228152e66a95109bedb71bbe",
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def grader():
    root = Path(hm_metric.__file__).resolve().parents[1]
    env = dict(json=json, re=re, BaseModel=BaseModel, Field=Field, asyncio=asyncio,
               HM_JUDGE_PROMPT=HM_JUDGE_PROMPT, JUDGE_SYSTEM_PROMPT=JUDGE_SYSTEM_PROMPT)
    for name, pin in PINS.items():
        check(sha256((root / name).read_bytes()).hexdigest() == pin, f"upstream mismatch in {name}")
    # The optional NLP metrics need large unrelated dependencies. Load only the
    # original definitions used to validate and parse the LLM judge's output.
    for name, names in [("utils/nlp_metrics.py", {"LLMGrade", "extract_label_json"}),
                        ("halumem/hm_eval.py", {"hm_grader"})]:
        tree = ast.parse((root / name).read_bytes())
        tree.body = [n for n in tree.body if getattr(n, "name", None) in names]
        check(len(tree.body) == len(names), "missing definition")
        exec(compile(tree, name, "exec"), env)
    return env["hm_grader"]


async def evaluate(grade, job, row, template):
    answer = row["answer"]
    check(isinstance(answer, str) and answer.strip() and answer != "pending", "invalid answer")
    check(row["judge"] == JUDGE and row["reader"], "missing or unexpected model")
    check(isinstance(row["verdict"], str) and row["verdict"].strip(), "missing verdict")
    check(all(type(row[k]) is int and row[k] >= 0 for k in USAGE), "invalid token count")
    check(all(re.fullmatch(r"[0-9a-f]{64}", row[k]) for k in ("request", "judge_request")), "request digest")
    q, ref = job["question"], job["golden_answer"]
    rendered = template["user"].format(question=q, golden_answer=ref, response=answer)
    expected = [{"role": "system", "content": template["system"]}, {"role": "user", "content": rendered}]
    calls = 0

    async def create(*, model, temperature, messages):
        nonlocal calls
        calls += 1
        check(model == JUDGE and messages == expected and temperature == 0, "judge input")
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=row["verdict"]))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    correct = await grade(client, JUDGE, q, ref, answer, asyncio.Semaphore(1))
    check(calls == 1 and type(correct) is bool, "incomplete grade")
    return correct


async def replay(folder, results):
    jobs = json.loads((folder / "private_jobs.json").read_bytes())
    template = json.loads((folder / "template.json").read_bytes())
    outputs = json.loads(results.read_bytes())
    check(sha256(compact([jobs, template])).hexdigest() == BOUND, "unexpected queue")
    check(len(jobs) == len(outputs) == 3467, "incomplete coverage")
    grade = grader()
    records, metric = [], {}
    for i, (job, row) in enumerate(zip(jobs, outputs, strict=True)):
        check(row["index"] == job["index"] == i and row["key"] == job["key"], "order changed")
        prompt = (folder / "prompts" / f"{i:04d}.txt").read_bytes()
        check(sha256(prompt).hexdigest() == job["key"], "reader input mismatch")
        correct = await evaluate(grade, job, row, template)
        metric[str(i)] = dict(status="success", user_id=str(job["group"]), category=job["category"],
                              difficulty=job["difficulty"], llm_judgments={"judgment_1": correct})
        records.append(dict(index=i, key=job["key"], group=job["group"], category=job["category"],
                            answer_sha256=sha256(row["answer"].encode()).hexdigest(), correct=correct,
                            tokens=[row[k] for k in USAGE]))
    with TemporaryDirectory() as store, chdir(store), open(os.devnull, "w") as sink, redirect_stdout(sink):
        path = Path(store) / "aimemorybook_hm_grades.json"
        hm_metric.calculate_scores(metric, str(path), str(Path(store) / "scores.xlsx"))
        result = json.loads(path.read_bytes())

    def summary(items, upstream):
        passed = sum(r["correct"] for r in items)
        check(upstream["total"] == len(items) and abs(passed / len(items) - upstream["llm_judge_score"]) < 1e-12,
              "upstream score mismatch")
        return dict(correct=passed, total=len(items), percent=round(100 * passed / len(items), 6))

    categories = {name: summary([r for r in records if r["category"] == name], value)
                  for name, value in result["category_scores"].items()}
    totals = sum(value["total"] for value in result["category_scores"].values())
    overall = summary(records, dict(total=totals, **result["metrics"]))
    return dict(queue_sha256=BOUND, overall=overall, categories=categories,
                unique_prompts=len({r["key"] for r in records}), token_fields=USAGE,
                models={k: dict(Counter(r[k] for r in outputs)) for k in ("reader", "judge")},
                usage={k: sum(r[k] for r in outputs) for k in USAGE}, records=records)


if __name__ == "__main__":
    folder, results, report = map(Path, sys.argv[1:])
    data = asyncio.run(replay(folder.resolve(), results.resolve()))
    with report.open("xb") as f:
        f.write(compact(data) + b"\n")
    print({k: v for k, v in data.items() if k != "records"})

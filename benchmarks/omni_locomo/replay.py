"""Offline verification with OmniMemEval's original judge and score function."""

import ast
import asyncio
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace

from pydantic import BaseModel, Field
from benchmarks.omni_locomo.prepare import check, compact
from benchmarks.omni_locomo.regenerate import BOUND
from locomo import locomo_metric
from utils.prompts import JUDGE_SYSTEM_PROMPT, JUDGE_PROMPT

ROOT = Path(locomo_metric.__file__).resolve().parent.parent
JUDGE = "gpt-4o-mini-2024-07-18"
USAGE = ("input", "output", "judge_input", "judge_output")


def grader():
    """Load only the checksum-pinned definitions needed for the LLM metric."""
    env = dict(json=json, re=re, asyncio=asyncio, BaseModel=BaseModel, Field=Field,
               JUDGE_SYSTEM_PROMPT=JUDGE_SYSTEM_PROMPT, JUDGE_PROMPT=JUDGE_PROMPT)
    for name, digest, names in (
        ("utils/prompts.py", "0e0eadc6a476a89f8d5f8b60e37a0139585b998e228152e66a95109bedb71bbe", set()),
        ("locomo/locomo_metric.py", "be797e46dd98d79c7bffa0e327e50cf01bee1658d074ad4685979815310f469c", set()),
        ("utils/nlp_metrics.py", "051d28e728724685c06f88974e6bf21fd8e8d3d3b3282e5d3812da9a21ecdbc4",
         {"LLMGrade", "extract_label_json"}),
        ("locomo/locomo_eval.py", "dfc7cc818e094b6a41620e23033438a82c3f9cde857fc67e8859b40d99feb64b",
         {"locomo_grader"}),
    ):
        raw = (ROOT / name).read_bytes()
        check(sha256(raw).hexdigest() == digest, f"unexpected upstream {name}")
        if names:
            tree = ast.parse(raw)
            tree.body = [node for node in tree.body if getattr(node, "name", None) in names]
            check(len(tree.body) == len(names), "missing upstream definition")
            exec(compile(tree, name, "exec"), env)
    return env["locomo_grader"]


async def replay(jobs, template, outputs):
    check(len(jobs) == len(outputs) == 1540, "incomplete queue")
    check(sha256(compact([jobs, template])).hexdigest() == BOUND, "job/template mismatch")
    evaluate = grader()
    records = defaultdict(list)
    audit = []
    for i, (job, row) in enumerate(zip(jobs, outputs, strict=True)):
        check(job["index"] == i and job["key"] == row["key"], "result order mismatch")
        question, reference = job["question"], job["golden_answer"]
        answer, verdict = row["answer"], row["verdict"]
        check(isinstance(answer, str) and answer.strip(), "missing answer")
        check(isinstance(verdict, str) and verdict.strip(), "missing verdict")
        check(all(type(row[k]) is int and row[k] >= 0 for k in USAGE), "invalid usage")
        expected = [
            {"role": "system", "content": template["system"]},
            {"role": "user", "content": template["user"].format(
                question=question, golden_answer=reference, response=answer)},
        ]

        async def create(*, model, messages, temperature):
            check(model == JUDGE and temperature == 0 and messages == expected, "judge prompt")
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=verdict))])

        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        value = await evaluate(client, JUDGE, question, reference, answer, asyncio.Semaphore(1))
        check(type(value) is bool, "missing boolean label")
        records[str(job["group"])].append(dict(status="success", category=job["category"],
                                               llm_judgments={"judgment_1": value}))
        audit.append(dict(index=i, key=job["key"], group=job["group"], category=job["category"],
                          answer_sha256=sha256(answer.encode()).hexdigest(),
                          verdict_sha256=sha256(verdict.encode()).hexdigest(),
                          correct=value, **{k: row[k] for k in USAGE}))
    metrics = locomo_metric.calculate_scores(records)
    results = {}
    for category in (1, 2, 3, 4, None):
        items = [row for row in audit if category is None or row["category"] == category]
        actual = metrics["metrics"] if category is None else metrics["category_scores"][category]
        correct = sum(item["correct"] for item in items)
        check(items and abs(actual["llm_judge_score"] - correct / len(items)) < 1e-12, "aggregation")
        results[str(category or "overall")] = dict(correct=correct, n=len(items))
    return dict(counts=results, calls=len(audit), tokens={k: sum(row[k] for row in audit) for k in USAGE},
                records=audit)


def main():
    queue, path, target = map(Path, sys.argv[1:])
    jobs = json.loads((queue / "private_jobs.json").read_bytes())
    template = json.loads((queue / "template.json").read_bytes())
    result = asyncio.run(replay(jobs, template, json.loads(path.read_bytes())))
    with target.open("xb") as out:
        out.write(compact(result))
    print(result["counts"])


if __name__ == "__main__":
    main()

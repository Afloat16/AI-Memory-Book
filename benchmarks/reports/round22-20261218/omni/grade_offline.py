"""Replay raw verdicts through OmniMemEval's original LLM grader and metric."""
import ast
import asyncio
import contextlib
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
import re
import tempfile

from pydantic import BaseModel, Field
from benchmarks.omni22 import paid
from longmemeval import lme_metric
from utils.prompts import JUDGE_SYSTEM_PROMPT, JUDGE_PROMPT

JUDGE = "gpt-4o-mini-2024-07-18"
TOKEN_FIELDS = ("input", "output", "judge_input", "judge_output")
ROOT = Path(lme_metric.__file__).resolve().parent.parent


def check(ok, why):
    if not ok:
        raise ValueError(why)


def source(path, expected):
    raw = (ROOT / path).read_bytes()
    check(sha256(raw).hexdigest() == expected, f"upstream changed: {path}")
    return raw


def grader():
    # No models or unrelated optional NLP metrics are initialized on replay.
    source("longmemeval/lme_metric.py", "92f33e1fb2865b1d8d65e5fbfd0ed905b690475debf54ae99b32cea91e2d4c8e")
    source("utils/prompts.py", "0e0eadc6a476a89f8d5f8b60e37a0139585b998e228152e66a95109bedb71bbe")
    environment = dict(json=json, re=re, asyncio=asyncio, BaseModel=BaseModel, Field=Field,
                       JUDGE_SYSTEM_PROMPT=JUDGE_SYSTEM_PROMPT, JUDGE_PROMPT=JUDGE_PROMPT)
    for path, digest, names in (
        ("utils/nlp_metrics.py", "051d28e728724685c06f88974e6bf21fd8e8d3d3b3282e5d3812da9a21ecdbc4",
         {"LLMGrade", "extract_label_json"}),
        ("longmemeval/lme_eval.py", "5064f8236f52a8546f0df67a48141fbe38e583da2a58c3e12edca51024a81306",
         {"lme_grader"}),
    ):
        tree = ast.parse(source(path, digest))
        tree.body = [node for node in tree.body if getattr(node, "name", None) in names]
        check(len(tree.body) == len(names), "missing upstream definition")
        exec(compile(tree, path, "exec"), environment)
    return environment["lme_grader"]


def json_text(record):
    return json.dumps(record, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


async def replay(jobs, rows, outputs, template, out):
    evaluate = grader()
    check(len(outputs) == len(jobs) == len(rows) == 500, "incomplete results")
    judged, audit = {}, []
    for i, (job, row, raw) in enumerate(zip(jobs, rows, outputs, strict=True)):
        check(row["index"] == i and raw["key"] == job["key"], f"misaligned result {i}")
        answer = row["answer"]
        check(answer == raw["answer"] and isinstance(answer, str) and answer.strip(), "invalid answer")
        check(isinstance(raw["verdict"], str), "invalid verdict")
        check(all(type(raw[k]) is int and raw[k] >= 0 for k in TOKEN_FIELDS), "invalid usage")
        q, ref = job["question"], job["golden_answer"]
        prompt = (out / "prompts" / (job["key"] + ".json")).read_bytes()
        check(paid.sha(prompt) == job["key"], "wrong prompt")
        request = paid.reader(prompt.decode())
        grade_request = paid.judge(job, template, answer)
        check(paid.sha(paid.compact(request)) == raw["request"], "reader request mismatch")
        check(paid.sha(paid.compact(grade_request)) == raw["judge_request"], "judge request mismatch")
        check(raw["reader"] and raw["judge"], "missing model metadata")
        expected = [
            {"role": "system", "content": template["system"]},
            {"role": "user", "content": template["user"].format(question=q, golden_answer=ref, response=answer)},
        ]

        async def create(*, model, messages, temperature):
            check(model == JUDGE and temperature == 0 and messages == expected == grade_request["messages"], "judge input changed")
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=raw["verdict"]))])

        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        value = await evaluate(client, JUDGE, q, ref, answer, asyncio.Semaphore(1))
        check(type(value) is bool and row["id"] not in judged, "invalid or duplicate result")
        category = row["category"]
        judged[row["id"]] = dict(status="success", category=category, llm_judgments={"judgment_1": value})
        audit.append(dict(index=i, question_id=row["id"], category=category, key=job["key"],
                          answer_sha256=sha256(answer.encode()).hexdigest(), verdict=raw["verdict"],
                          correct=value, reader=raw["reader"], judge=raw["judge"],
                          request=raw["request"], judge_request=raw["judge_request"],
                          **{k: raw[k] for k in TOKEN_FIELDS}))
    return judged, audit


def grade(out, jobs, rows):
    outputs = json.loads((out / "results.json").read_bytes())
    template = json.loads((out / "template.json").read_bytes())
    judged, audit = asyncio.run(replay(jobs, rows, outputs, template, out))
    # Keep the upstream reports private. Only export scores with a real denominator.
    with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
        path = Path("aimemorybook_lme_grades.json")
        lme_metric.calculate_scores(judged, str(path), "scores.xlsx")
        scores = json.loads(path.read_bytes())

    def score(items, actual):
        correct = sum(record["correct"] for record in items)
        check(len(items) and abs(correct / len(items) - actual) < 1e-12, "aggregate mismatch")
        return dict(correct=correct, total=len(items), percent=round(100 * actual, 6))

    by_category = {
        k: score([r for r in audit if r["category"] == k], v["llm_judge_score"])
        for k, v in scores["category_scores"].items()
    }
    check(sum(v["total"] for v in by_category.values()) == 500 and len(by_category) == 6,
          "missing category")
    totals = dict(
        overall=score(audit, scores["metrics"]["llm_judge_score"]),
        categories=by_category,
        usage={k: sum(x[k] for x in audit) for k in TOKEN_FIELDS},
    )
    (out / "audit.jsonl").write_text("".join(json_text(x) + "\n" for x in audit), encoding="utf8")
    (out / "scores.json").write_text(json.dumps(totals, indent=2, sort_keys=True) + "\n")
    print(totals)

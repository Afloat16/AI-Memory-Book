"""Bind the sealed offline queue to a separate private judge manifest."""

from hashlib import sha256
import json
from pathlib import Path
import sys

from benchmarks.omni_locomo.prepare import check, compact, source
from locomo.locomo_common import filter_eval_qas
from utils.prompts import JUDGE_PROMPT, JUDGE_SYSTEM_PROMPT, LOCOMO_ANSWER_PROMPT


def manifest(dataset, path):
    queue = json.loads((path / "jobs.json").read_bytes())
    check(len(queue) == 1540, "queue size")
    template = json.loads((path / "template.json").read_bytes())
    check(template == dict(system=JUDGE_SYSTEM_PROMPT, user=JUDGE_PROMPT), "judge template")
    jobs = []
    for group, row in enumerate(source(dataset)):
        for qa in filter_eval_qas(row["qa"]):
            index = len(jobs)
            job = queue[index]
            content = (path / "prompts" / f"{index:04d}.txt").read_bytes()
            check(job["index"] == index and sha256(content).hexdigest() == job["key"], "prompt hash")
            check(job["bytes"] == len(content) <= 48000, "prompt size")
            question = qa["question"]
            prompt = LOCOMO_ANSWER_PROMPT.format(context="<CONTEXT>", question=question)
            before, after = prompt.split("<CONTEXT>")
            check(content.startswith(before.encode()) and content.endswith(after.encode()), "prompt")
            check(qa["answer"] is not None and qa["category"] in (1, 2, 3, 4), "invalid grade input")
            jobs.append(dict(index=index, key=job["key"], group=group, category=qa["category"],
                             question=question, golden_answer=qa["answer"]))
    check(len(jobs) == len(queue), "missing items")
    return jobs, template


if __name__ == "__main__":
    path = Path(sys.argv[2])
    jobs, template = manifest(Path(sys.argv[1]), path)
    with (path / "private_jobs.json").open("xb") as out:
        out.write(compact(jobs))
    print("bound rows", len(jobs), "distinct contents", len({j["key"] for j in jobs}))
    print("queue and template SHA-256", sha256(compact([jobs, template])).hexdigest())

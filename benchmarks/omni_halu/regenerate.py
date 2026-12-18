"""Reproduce the local prompt queue from checksum-bound public inputs."""
import ast
from datetime import datetime
from hashlib import sha256
import multiprocessing as mp
import os
from pathlib import Path
import sys
from urllib.request import urlopen

from benchmarks.omni_halu.fetch import save, work
from benchmarks.omni_halu.selector import Selector

BOUND = "045a71b906f7115f1fcf01c569560c23c8427746ea296ae8e69f67fb904ad3d1"
SOURCE = "0e0eadc6a476a89f8d5f8b60e37a0139585b998e228152e66a95109bedb71bbe"
URL = ("https://raw.githubusercontent.com/MemTensor/OmniMemEval/"
       "ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/scripts/utils/prompts.py")


def templates(path):
    if path:
        raw = path.read_bytes()
    else:
        with urlopen(URL, timeout=90) as response:
            raw = response.read(1000000)
    if sha256(raw).hexdigest() != SOURCE:
        raise ValueError("changed prompt definitions")
    names = {"CONTEXT_TEMPLATE", "HM_ANSWER_PROMPT", "JUDGE_SYSTEM_PROMPT", "HM_JUDGE_PROMPT"}
    result = {}
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in names:
                result[name] = ast.literal_eval(node.value)
    if set(result) != names:
        raise ValueError("missing prompts")
    return result


def normalize(sessions):
    records, dates = [], []
    for s in sessions:
        date = datetime.strptime(s.get("end_time", s.get("start_time", "")).strip(), "%b %d, %Y, %H:%M:%S")
        dates.append(date.strftime("%Y/%m/%d (%a) %H:%M"))
        records.append([{"role": m["role"], "content": m["content"]} for m in s["dialogue"]])
    return records, dates


def stage(task):
    out, prompts, start, group, user = task
    jobs = []
    memory = Selector(*normalize(user["sessions"]))
    try:
        for s in user["sessions"]:
            for item in s.get("questions", []):
                index = start + len(jobs)
                question = item["question"]
                raw = "\n".join(memory.search(question)[:200])
                if not raw or len(raw.encode()) > 14600:
                    raise ValueError("invalid context")
                context = prompts["CONTEXT_TEMPLATE"].format(memories=raw)
                text = prompts["HM_ANSWER_PROMPT"].format(context=context, question=question).encode()
                with (out / "prompts" / f"{index:04d}.txt").open("xb") as f:
                    f.write(text)
                jobs.append(dict(index=index, group=group, key=sha256(text).hexdigest(), question=question,
                                 category=item["question_type"], difficulty=item["difficulty"],
                                 golden_answer=item["answer"]))
    finally:
        memory.close()
    return jobs


def regenerate(source=Path("input"), out=Path("halu"), local_prompts=None):
    if os.getenv("OPENAI_API_KEY") or os.getenv("OPENROUTER_API_KEY"):
        raise RuntimeError("regenerate without credentials")
    os.umask(0o077)
    prompts = templates(local_prompts)
    template = dict(system=prompts["JUDGE_SYSTEM_PROMPT"], user=prompts["HM_JUDGE_PROMPT"])
    out.mkdir()
    (out / "prompts").mkdir()
    with mp.get_context("spawn").Pool(int(os.getenv("HALU_WORKERS", "3"))) as pool:
        tasks = [(out, prompts, *row) for row in work(source)]
        digest = save(out, pool.imap(stage, tasks), template)
    if digest != BOUND:
        raise ValueError("queue digest mismatch")


if __name__ == "__main__":
    regenerate(*(Path(arg) for arg in sys.argv[1:]))

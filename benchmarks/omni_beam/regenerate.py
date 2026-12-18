"""Recreate the private BEAM queue on a credential-free runner.

Use BEAM by Tavakoli et al., CC BY-SA 4.0. Keep prompts and reference
rubrics private. Do not execute code from the downloaded text files.
"""

import ast
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from hashlib import sha256
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import duckdb
from benchmarks.omni_beam.archive import build_context

URL = ("https://huggingface.co/datasets/Mohammadta/BEAM/resolve/"
       "3205395e897e7318c7b094ef4e6047b9b82dbb03/data/100K-00000-of-00001.parquet")
DATA = "c0519be25907005ba873c927c50877471d550873039d96c041554d0075a78ace"
PROMPTS = ("https://raw.githubusercontent.com/MemTensor/OmniMemEval/"
           "ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/scripts/utils/prompts.py")
SOURCE = "0e0eadc6a476a89f8d5f8b60e37a0139585b998e228152e66a95109bedb71bbe"
BOUND = "e94fa065efc9472d5793f68c61326178a8bc04eb28eff6fdb0c82525ac9ccb88"


def public(url, expected, source=None):
    if source is None:
        with urlopen(url, timeout=120) as response:
            raw = response.read(6_000_000)
    else:
        raw = Path(source).read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("unexpected public download")
    return raw


def compact(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def regenerate_group(args):
    group, chat, questions, prompts = args
    sessions, dates = [], []
    for messages in chat:
        date = datetime.strptime(messages[0]["time_anchor"], "%B-%d-%Y")
        dates.append(date.strftime("%Y/%m/%d (%a) %H:%M"))
        sessions.append([dict(role=m["role"], content=m["content"]) for m in messages])
    keys = []
    for offset, question in enumerate(questions):
        index = 20 * group + offset
        blocks = build_context(question, sessions, dates, max_bytes=70000)
        history = "\n".join(json.dumps(b, ensure_ascii=False, separators=(",", ":"))
                            for b in blocks[:200])
        context = prompts["CONTEXT_TEMPLATE"].format(memories=history)
        raw = prompts["BEAM_ANSWER_PROMPT"].format(context=context, question=question).encode()
        if not history or len(raw) > 73000:
            raise ValueError("unexpected reader input")
        with (Path("wide/prompts") / f"{index:04d}.txt").open("xb") as stream:
            stream.write(raw)
        keys.append(sha256(raw).hexdigest())
    return group, keys


def regenerate(parquet=None, prompt_file=None):
    if os.getenv("OPENAI_API_KEY") or os.getenv("OPENROUTER_API_KEY"):
        raise RuntimeError("regenerate without credentials")
    os.umask(0o077)
    with TemporaryDirectory() as d:
        raw = Path(d) / "source.parquet"
        raw.write_bytes(public(URL, DATA, parquet))
        table = duckdb.read_parquet(str(raw))
        rows = [dict(zip(table.columns, values)) for values in table.fetchall()]
    if len(rows) != 20:
        raise ValueError("incomplete BEAM split")
    wanted = {"CONTEXT_TEMPLATE", "BEAM_ANSWER_PROMPT", "BEAM_RUBRIC_ITEM_JUDGE_PROMPT",
              "BEAM_EVENT_ORDERING_JUDGE_PROMPT"}
    prompts = {}
    for node in ast.parse(public(PROMPTS, SOURCE, prompt_file)).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in wanted:
                prompts[name] = ast.literal_eval(node.value)
    template = dict(system="You are a precise and fair evaluation judge.",
                    user=prompts.pop("BEAM_RUBRIC_ITEM_JUDGE_PROMPT"),
                    ordering=prompts.pop("BEAM_EVENT_ORDERING_JUDGE_PROMPT"))
    out = Path("wide")
    out.mkdir()
    (out / "prompts").mkdir()
    tasks, ordered = [], []
    for group, row in enumerate(rows):
        probes = ast.literal_eval(row["probing_questions"])
        questions = [q["question"] for qs in probes.values() for q in qs]
        if len(questions) != 20:
            raise ValueError("unexpected group")
        tasks.append((group, row["chat"], questions, prompts))
        ordered.extend((group, dimension, q) for dimension, qs in probes.items() for q in qs)
    keys = []
    with ProcessPoolExecutor(max_workers=3) as pool:
        for group, hashes in pool.map(regenerate_group, tasks):
            keys.extend((group, key) for key in hashes)
    jobs = []
    for index, ((group, dimension, q), (actual, key)) in enumerate(zip(ordered, keys, strict=True)):
        if group != actual:
            raise ValueError("queue order mismatch")
        jobs.append(dict(index=index, key=key, group=group, category=dimension,
                         question=q["question"], rubric=q["rubric"]))
    digest = sha256(compact([jobs, template])).hexdigest()
    if digest != BOUND:
        raise ValueError("queue mismatch")
    (out / "private_jobs.json").write_bytes(compact(jobs))
    (out / "template.json").write_bytes(compact(template))
    print("Verified", len(jobs), "items", digest)


if __name__ == "__main__":
    regenerate(*sys.argv[1:])

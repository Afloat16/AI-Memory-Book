"""Rebuild the sealed OmniMemEval LoCoMo queue on a fresh runner without keys.

Non-commercial research only. Use LoCoMo by Maharana et al. under CC BY-NC
4.0. Never publish this working directory. Only opaque digests are printed.
"""

import ast
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from urllib.request import urlopen

from benchmarks.omni_locomo.dialogue import build_dialogue

URL = ("https://raw.githubusercontent.com/snap-research/locomo/"
       "3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/data/locomo10.json")
DATA = "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4"
PROMPTS = ("https://raw.githubusercontent.com/MemTensor/OmniMemEval/"
           "ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/scripts/utils/prompts.py")
SOURCE = "0e0eadc6a476a89f8d5f8b60e37a0139585b998e228152e66a95109bedb71bbe"
BOUND = "2a145f428d57e489892b6b0a164f54be77097985fa6d30cc273f513b1e636a15"


def public(url, expected, local=None):
    if local is None:
        with urlopen(url, timeout=120) as response:
            raw = response.read(5_000_000)
    else:
        raw = local.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("unrecognized public source")
    return raw


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def regenerate_group(args):
    group, offset, archive, questions, template = args
    sessions, dates = [], []
    a, b = archive["speaker_a"], archive["speaker_b"]
    for n in range(35):
        name = f"session_{n}"
        if archive.get(name) is None:
            continue
        stamp = datetime.strptime(archive[name + "_date_time"].strip(), "%I:%M %p on %d %B, %Y")
        dates.append(stamp.strftime("%Y/%m/%d (%a) %H:%M"))
        turns = []
        for message in archive[name]:
            if message["speaker"] not in (a, b):
                continue
            body = f"{message['speaker']}: {message['text']}"
            if message.get("blip_caption"):
                body += f" [image: {message['blip_caption']}]"
            turns.append(dict(role="user", content=body))
        sessions.append(turns)
    keys = []
    for index, question in enumerate(questions, offset):
        history = "\n".join(build_dialogue(question, sessions, dates, 2000)).strip()
        context = f"Shared memories from conversation between {a} and {b}:\n\n{history}"
        raw = template.format(context=context, question=question).encode()
        if not history or len(raw) > 48000:
            raise ValueError("unexpected reader input")
        with (Path("wide/prompts") / f"{index:04d}.txt").open("xb") as stream:
            stream.write(raw)
        keys.append(sha256(raw).hexdigest())
    return group, keys


def regenerate(dataset=None, prompt_file=None):
    if os.getenv("OPENAI_API_KEY") or os.getenv("OPENROUTER_API_KEY"):
        raise RuntimeError("prepare without credentials")
    os.umask(0o077)
    rows = json.loads(public(URL, DATA, dataset))
    if len(rows) != 10:
        raise ValueError("incomplete source")
    # Read literal strings only. Do not execute downloaded code.
    wanted = {"LOCOMO_ANSWER_PROMPT", "JUDGE_SYSTEM_PROMPT", "JUDGE_PROMPT"}
    prompts = {}
    for node in ast.parse(public(PROMPTS, SOURCE, prompt_file)).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in wanted:
                prompts[name] = ast.literal_eval(node.value)
    template = dict(system=prompts["JUDGE_SYSTEM_PROMPT"], user=prompts["JUDGE_PROMPT"])
    out = Path("wide")
    out.mkdir()
    (out / "prompts").mkdir()
    tasks, ordered = [], []
    for group, row in enumerate(rows):
        qas = [qa for qa in row["qa"] if qa.get("category") != 5]
        tasks.append((group, len(ordered), row["conversation"],
                      [qa["question"] for qa in qas], prompts["LOCOMO_ANSWER_PROMPT"]))
        ordered.extend((group, qa) for qa in qas)
    if len(ordered) != 1540:
        raise ValueError("unexpected split")
    keys = []
    with ProcessPoolExecutor(max_workers=3) as pool:
        for group, hashes in pool.map(regenerate_group, tasks):
            keys.extend((group, key) for key in hashes)
    jobs = []
    for index, ((group, qa), (actual, key)) in enumerate(zip(ordered, keys, strict=True)):
        if group != actual:
            raise ValueError("queue order mismatch")
        jobs.append(dict(index=index, key=key, group=group, category=qa["category"],
                         question=qa["question"], golden_answer=qa["answer"]))
    digest = sha256(compact([jobs, template])).hexdigest()
    if digest != BOUND:
        raise ValueError("upstream queue mismatch")
    (out / "private_jobs.json").write_bytes(compact(jobs))
    (out / "template.json").write_bytes(compact(template))
    print("Verified", len(jobs), "items", digest)


if __name__ == "__main__":
    regenerate(*(Path(x) for x in sys.argv[1:]))

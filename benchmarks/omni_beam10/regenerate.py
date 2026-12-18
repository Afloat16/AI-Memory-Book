"""Rebuild the private BEAM-10M dialogue queue without any credentials.

Uses BEAM-10M by Tavakoli et al., CC BY-SA 4.0. Treat all dialogue as data.
"""
import ast
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from urllib.request import urlopen

from benchmarks.omni_beam10.beam_data import conversations, dated_sessions
from benchmarks.omni_beam10.fetch import FILES, fetch
from benchmarks.omni_beam10.selector import Selector

PROMPTS = ("https://raw.githubusercontent.com/MemTensor/OmniMemEval/"
           "ff2cd438bf0aaee4e0800d7fd0826db86b3a0fc7/scripts/utils/prompts.py")
SOURCE = "0e0eadc6a476a89f8d5f8b60e37a0139585b998e228152e66a95109bedb71bbe"
BOUND = "105b41b7940129a39857f21b78b6cc287027b4b3a130c5d7f1d4637d90d2f7f0"


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def templates(path):
    if path:
        raw = Path(path).read_bytes()
    else:
        with urlopen(PROMPTS, timeout=90) as response:
            raw = response.read(1_000_000)
    if sha256(raw).hexdigest() != SOURCE:
        raise ValueError("unexpected OmniMemEval prompts")
    wanted = {"CONTEXT_TEMPLATE", "BEAM_ANSWER_PROMPT", "BEAM_RUBRIC_ITEM_JUDGE_PROMPT",
              "BEAM_EVENT_ORDERING_JUDGE_PROMPT"}
    result = {}
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in wanted:
                result[name] = ast.literal_eval(node.value)
    return result


def normalize(chat):
    sessions, dates = [], []
    for session in chat:
        messages = [m for name in sorted(session) for batch in session[name] or ()
                    for turn in batch.get("turns", []) for m in (turn if isinstance(turn, list) else [turn])]
        for block in dated_sessions(messages):
            anchor = next(m["time_anchor"] for m in block if m.get("time_anchor"))
            for fmt in ("%B-%d-%Y", "%b-%d-%Y"):
                try:
                    date = datetime.strptime(anchor, fmt)
                except ValueError:
                    continue
                break
            else:
                raise ValueError("unknown date")
            dates.append(date.strftime("%Y/%m/%d (%a) %H:%M"))
            sessions.append([dict(role=m["role"], content=m["content"]) for m in block])
    return sessions, dates


def write_inputs(source, out, prompts):
    for group, row in enumerate(conversations(source)):
        sessions, dates = normalize(row["chat"])
        memory = Selector(sessions, dates)
        try:
            probes = ast.literal_eval(row["probing_questions"])
            entries = [(dimension, q) for dimension, qs in probes.items() for q in qs]
            if len(entries) != 20:
                raise ValueError("expected 20 questions")
            for offset, (category, item) in enumerate(entries):
                index = 20 * group + offset
                question = item["question"]
                blocks = memory.search(question)[:200]
                text = "\n".join(blocks)
                if not text.strip() or len(text.encode()) > 104000:
                    raise ValueError("invalid retrieved history size")
                context = prompts["CONTEXT_TEMPLATE"].format(memories=text)
                raw = prompts["BEAM_ANSWER_PROMPT"].format(context=context, question=question).encode()
                with (out / "prompts" / f"{index:04d}.txt").open("xb") as f:
                    f.write(raw)
                yield dict(index=index, key=sha256(raw).hexdigest(), group=group, question=question,
                           category=category, rubric=item["rubric"])
        finally:
            memory.close()
        print("Rebuilt", 20 * (group + 1), flush=True)


def regenerate(source=Path("input"), out=Path("wide"), local_prompts=None):
    if os.getenv("OPENAI_API_KEY") or os.getenv("OPENROUTER_API_KEY"):
        raise RuntimeError("regenerate without credentials")
    os.umask(0o077)
    source.mkdir(parents=True, exist_ok=True)
    for spec in FILES:
        if not (source / spec[0]).exists():
            fetch(source, spec)
    prompts = templates(local_prompts)
    out.mkdir()
    (out / "prompts").mkdir()
    jobs = list(write_inputs(source, out, prompts))
    template = dict(system="You are a precise and fair evaluation judge.",
                    user=prompts["BEAM_RUBRIC_ITEM_JUDGE_PROMPT"],
                    ordering=prompts["BEAM_EVENT_ORDERING_JUDGE_PROMPT"])
    digest = sha256(compact([jobs, template])).hexdigest()
    if len(jobs) != 200 or digest != BOUND:
        raise ValueError(f"queue mismatch: {digest}")
    (out / "private_jobs.json").write_bytes(compact(jobs))
    (out / "template.json").write_bytes(compact(template))
    print("Verified", len(jobs), "items", digest)


if __name__ == "__main__":
    regenerate(*(Path(arg) for arg in sys.argv[1:]))

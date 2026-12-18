"""Offline evidence and token estimate for the sealed four-category queue."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

import tiktoken

from benchmarks.omni_locomo.prepare import source, check
from benchmarks.public_memory import evidence_ids
from locomo.locomo_common import filter_eval_qas
from utils.time import parse_locomo_time
from utils.prompts import LOCOMO_ANSWER_PROMPT, JUDGE_PROMPT, JUDGE_SYSTEM_PROMPT


def index_archive(archive):
    units = {}
    for key in archive:
        if not re.fullmatch(r"session_\d+", key):
            continue
        date = parse_locomo_time(archive[key + "_date_time"]).strftime("%Y/%m/%d (%a) %H:%M")
        for item in archive[key]:
            text = f"{item['speaker']}: {item['text']}"
            if item.get("blip_caption"):
                text += f" [image: {item['blip_caption']}]"
            units[item["dia_id"]] = date, text
    return units


def history(content, query, job):
    template = LOCOMO_ANSWER_PROMPT.format(context="%%%HISTORY%%%", question=query)
    before, after = template.split("%%%HISTORY%%%")
    check(content.startswith(before) and content.endswith(after), "reader template")
    shared = content[len(before):-len(after)]
    raw = shared.split("\n\n", 1)[1]
    check(sha256(raw.encode()).hexdigest() == job["history_sha256"], "history mismatch")
    dates = list(re.finditer(r"(?m)^\d{4}/\d{2}/\d{2} \(\w+\) \d{2}:\d{2}$", raw))
    dated = defaultdict(str)
    for index, stamp in enumerate(dates):
        end = dates[index + 1].start() if index + 1 < len(dates) else len(raw)
        dated[stamp.group()] += raw[stamp.end():end] + "\n"
    return dated


def visible(unit, dated):
    date, text = unit
    return "\n" + text + "\n" in dated.get(date, "")


def assess(path, queue):
    jobs = json.loads((queue / "jobs.json").read_bytes())
    check(len(jobs) == 1540, "queue size")
    answers = []
    for index, job in enumerate(jobs):
        content = (queue / "prompts" / f"{index:04d}.txt").read_bytes()
        check(job["index"] == index and sha256(content).hexdigest() == job["key"], "reader input")
        check(len(content) == job["bytes"] <= 48000, "input budget")
        answers.append(content.decode())
    enc = tiktoken.get_encoding("o200k_base")
    instructions = Path(__file__).with_name("reader.txt").read_bytes()
    instruction_tokens = len(enc.encode_ordinary(instructions.decode()))
    counts = defaultdict(Counter)
    index = reader_tokens = judge_prefix = 0
    for row in source(path):
        units = index_archive(row["conversation"])
        for qa in filter_eval_qas(row["qa"]):
            dated = history(answers[index], qa["question"], jobs[index])
            references = evidence_ids(qa.get("evidence", []))
            known = [units[ref] for ref in references if ref in units]
            hits = sum(visible(unit, dated) for unit in known)
            for bucket in ("all", str(qa["category"])):
                c = counts[bucket]
                c["items"] += 1
                c["any"] += int(hits > 0)
                c["full"] += int(bool(references) and hits == len(references))
                c["unmarked"] += int(not references)
                c["unknown_ref_items"] += int(len(known) < len(references))
                c["refs"] += len(references)
                c["unknown_refs"] += len(references) - len(known)
                c["retained"] += hits
            reader_tokens += len(enc.encode_ordinary(answers[index])) + instruction_tokens + 20
            judge_text = JUDGE_PROMPT.format(question=qa["question"], golden_answer=qa["answer"],
                                            response="")
            judge_prefix += sum(len(enc.encode_ordinary(t)) for t in (JUDGE_SYSTEM_PROMPT, judge_text)) + 16
            index += 1
    check(index == len(jobs), "missing items")
    return dict(queue_sha256=sha256((queue / "jobs.json").read_bytes()).hexdigest(),
                instructions_sha256=sha256(instructions).hexdigest(), instruction_tokens=instruction_tokens,
                coverage=counts, max_bytes=max(job["bytes"] for job in jobs),
                text_bytes=sum(job["bytes"] for job in jobs),
                o200k_reader_estimate=reader_tokens, o200k_judge_without_answers=judge_prefix)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("queue", type=Path)
    args = parser.parse_args()
    print(json.dumps(assess(args.dataset, args.queue), indent=2, sort_keys=True))

"""Verify every captured conversation against its source, without a model."""

from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys

from benchmarks.omni_locomo.prepare import check, compact, source
from benchmarks.omni_locomo.regenerate import BOUND
from locomo.locomo_common import filter_eval_qas
from utils.prompts import LOCOMO_ANSWER_PROMPT


def archive_by_date(archive):
    entries = {}
    for n in range(35):
        label = f"session_{n}"
        if archive.get(label) is None:
            continue
        stamp = datetime.strptime(archive[label + "_date_time"].strip(), "%I:%M %p on %d %B, %Y")
        date = stamp.strftime("%Y/%m/%d (%a) %H:%M")
        messages = []
        for message in archive[label]:
            text = f"{message['speaker']}: {message['text']}"
            if message.get("blip_caption"):
                text += f" [image: {message['blip_caption']}]"
            messages.append(text)
        check(date not in entries, "duplicate session date")
        entries[date] = messages
    return entries


def verify_history(history, entries):
    counts = Counter()
    date, turn, gap = "", -1, False
    lines = history.split("\n")
    index = 0
    while index < len(lines):
        line = lines[index]
        if line in entries:
            check(date < line and not gap and (not date or turn >= 0), "session order")
            date, turn = line, -1
            counts["date_headers"] += 1
        elif line == "…":
            check(turn >= 0 and not gap, "ellipsis location")
            gap = True
            counts["gaps"] += 1
        else:
            check(bool(date), "missing date")
            messages = entries[date]
            # Respect embedded line breaks in the original messages.
            while any(t.startswith(line + "\n") for t in messages[turn + 1:]):
                index += 1
                check(index < len(lines), "partial turn")
                line += "\n" + lines[index]
            if turn < 0:
                choices = range(len(messages))
            elif gap:
                choices = range(turn + 2, len(messages))
            else:
                choices = range(turn + 1, min(turn + 2, len(messages)))
            # The upstream shared-context formatter strips trailing whitespace.
            matches = [j for j in choices if messages[j] == line or
                       (index + 1 == len(lines) and messages[j].rstrip() == line)]
            check(matches, "source, order or gap mismatch")
            turn = matches[0]
            counts["whole_turns"] += 1
            counts["with_caption"] += int(" [image: " in line)
            counts["trimmed_last_turn"] += int(messages[turn] != line)
            gap = False
        index += 1
    check(turn >= 0 and not gap, "incomplete session")
    return counts


def run(dataset, queue):
    jobs = json.loads((queue / "private_jobs.json").read_bytes())
    template = json.loads((queue / "template.json").read_bytes())
    check(sha256(compact([jobs, template])).hexdigest() == BOUND, "manifest")
    total = Counter()
    for group, row in enumerate(source(dataset)):
        archive = row["conversation"]
        entries = archive_by_date(archive)
        speakers = f"{archive['speaker_a']} and {archive['speaker_b']}"
        for qa in filter_eval_qas(row["qa"]):
            index = total["prompts"]
            job = jobs[index]
            content = (queue / "prompts" / f"{index:04d}.txt").read_bytes()
            check(job["index"] == index and job["group"] == group, "index")
            check(sha256(content).hexdigest() == job["key"], "prompt")
            before, after = LOCOMO_ANSWER_PROMPT.format(context="@@@", question=qa["question"]).split("@@@")
            before += f"Shared memories from conversation between {speakers}:\n\n"
            text = content.decode()
            check(text.startswith(before) and text.endswith(after), "unexpected template")
            history = text[len(before):-len(after)]
            check(len(history.encode()) <= 45000 and len(content) <= 48000, "size")
            total.update(verify_history(history, entries))
            total["prompts"] += 1
    check(total["prompts"] == len(jobs) == 1540, "incomplete")
    return total


if __name__ == "__main__":
    print(json.dumps(run(*(Path(arg) for arg in sys.argv[1:])), indent=2, sort_keys=True))

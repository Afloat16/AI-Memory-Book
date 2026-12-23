"""LoCoMo (Maharana et al., CC BY-NC 4.0). Audit text visibility only."""
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys

from benchmarks.public_memory import evidence_ids
from benchmarks.round24.dialogue import DialogueIndex


def archive(source):
    sessions, dates, units = [], [], {}
    for n in range(35):
        key = f"session_{n}"
        if key not in source:
            continue
        stamp = datetime.strptime(source[key + "_date_time"].strip(), "%I:%M %p on %d %B, %Y")
        date = stamp.strftime("%Y/%m/%d (%a) %H:%M")
        dates.append(date)
        batch = []
        for turn in source[key]:
            body = turn["text"]
            if turn.get("blip_caption"):
                body += f" [image: {turn['blip_caption']}]"
            text = turn["speaker"] + ": " + body
            units[turn["dia_id"]] = date, text
            batch.append(dict(role="user", content=text))
        sessions.append(batch)
    return sessions, dates, units


def decode(lines):
    result = defaultdict(str)
    names = None
    for block in lines:
        if block.startswith("Speakers by index (from 0): "):
            legend, block = block.split("\n", 1)
            names = json.loads(legend.split(": ", 1)[1])
        day, *turns = block.split("\n")
        restored = []
        for text in turns:
            if names and ":" in text and text.partition(":")[0].isdecimal():
                code, body = text.split(":", 1)
                text = names[int(code)] + ": " + body
            restored.append(text)
        result[day] += "\n" + "\n".join(restored) + "\n"
    return result


def evaluate(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4":
        raise ValueError("changed LoCoMo dataset")
    scores = defaultdict(Counter)
    for row in json.loads(raw):
        sessions, dates, units = archive(row["conversation"])
        with DialogueIndex(sessions, dates) as index:
            for qa in row["qa"]:
                if qa["category"] == 5:
                    continue
                before, after = index.compare(qa["question"])
                references = evidence_ids(qa["evidence"])
                visible = []
                for result in (before, after):
                    text = decode(result)
                    visible.append({k for k in references if k in units and
                                    "\n" + units[k][1] + "\n" in text[units[k][0]]})
                old, new = visible
                if not old <= new:
                    raise ValueError("lost evidence in compact rendering")
                for category in ("all", str(qa["category"])):
                    c = scores[category]
                    c["questions"] += 1
                    c["references"] += len(references)
                    for name, hits, result in (("prior", old, before), ("current", new, after)):
                        c[name + "_complete"] += int(bool(hits) and len(hits) == len(references))
                        c[name + "_any"] += int(bool(hits))
                        c[name + "_references"] += len(hits)
                        c[name + "_bytes"] += len("\n".join(result).encode())
        print("processed", scores["all"]["questions"], file=sys.stderr, flush=True)
    if scores["all"]["questions"] != 1540 or scores["all"]["prior_complete"] != 1470:
        raise ValueError(f"baseline mismatch {scores['all']}")
    return scores


if __name__ == "__main__":
    print(json.dumps(evaluate(Path(sys.argv[1])), indent=2, sort_keys=True))

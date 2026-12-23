"""Verify a complete private reader and scoring queue against the pinned datasets."""
from collections import Counter, defaultdict
import argparse
import json
from pathlib import Path

from .audit import assess
from .inputs import digest, read, templates
from .prepare import canonical, judges, message
from .retrieval import budget


def verify(track, path, prompt_file, root, expected=None):
    report = json.loads((root / "report.json").read_bytes())
    if expected and json.loads(expected.read_bytes()) != report:
        raise ValueError("receipt differs from the published result")
    data = read(track, path)
    spec = templates(prompt_file)
    rows = json.loads((root / "scoring/private_jobs.json").read_bytes())
    template = json.loads((root / "scoring/template.json").read_bytes())
    if (report["track"] != track or template != judges(track, spec)
            or digest(canonical([rows, template])) != report["queue_sha256"]):
        raise ValueError("changed scorer inputs")
    instructions = (root / "reader/instructions.txt").read_bytes()
    if (digest(instructions) != report["instructions_sha256"]
            or instructions != Path(__file__).with_name(track + ".txt").read_bytes()):
        raise ValueError("changed instructions")
    keys = []
    metrics = defaultdict(Counter)
    judgments = 0
    for group_id, group in enumerate(data):
        histories = []
        for category, item in group[1]:
            index = len(keys)
            job = rows[index]
            question = item["question"]
            raw = (root / "reader" / f"{index:04d}.txt").read_bytes()
            key = digest(raw)
            record = dict(index=index, group=group_id, key=key, category=category, question=question)
            # Check every requested judge prompt can be built using a placeholder.
            args = dict(question=question, response="(dry run)")
            if track == "halu":
                record.update(golden_answer=item["answer"], difficulty=item["difficulty"])
                template["user"].format(**args, golden_answer=item["answer"])
                judgments += 1
            else:
                record.update(rubric=item["rubric"])
                if category == "event_ordering":
                    ref = "\n".join(f"{i}. {v}" for i, v in enumerate(item["rubric"], 1))
                    template["ordering"].format(**args, reference_ordering=ref)
                    judgments += 1
                else:
                    for part in item["rubric"]:
                        template["user"].format(**args, rubric_item=part)
                        judgments += 1
            if job != record:
                raise ValueError("changed row or reference")
            prefix, suffix = message(spec, track, question, "\x00").split("\x00")
            text = raw.decode()
            history = text[len(prefix):len(text) - len(suffix)]
            if (not history or text != prefix + history + suffix
                    or len(history.encode()) > budget(track, question, True)):
                raise ValueError("reader envelope mismatch")
            histories.append(history)
            keys.append(key)
        for category, row in assess(track, group, histories):
            metrics[category].update(row)
            metrics["total"].update(row)
    if len(rows) != len(keys) or len(list((root / "reader").iterdir())) != len(rows) + 1:
        raise ValueError("missing or extra reader rows")
    if judgments != report["judgments_required"] or judgments != (878 if track == "beam" else 3467):
        raise ValueError("incomplete scoring queue")
    selected = report["profiles"]["expanded"]
    if (metrics != selected["counts"] or digest("".join(keys)) != selected["ordered_prompt_sha256"]
            or len(set(keys)) != selected["unique_prompts"]):
        raise ValueError("replay disagrees with reported retrieval")
    return dict(reader_inputs=len(keys), distinct=len(set(keys)), judge_templates_rendered=judgments)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track", choices=("beam", "halu"))
    for name in ("path", "prompt_file", "root"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--expected", type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())), sort_keys=True))

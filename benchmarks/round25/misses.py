"""Post-run breakdown of new retrieval by verdict in the last complete public audit."""
from collections import Counter
import json
from pathlib import Path
import sys

from .inputs import checked, read, templates
from .prepare import message
from .audit import assess

AUDIT = {
    "beam": "995078e892d171f79ae95034b865a47e473a315e6ed1a594370040b7308d415f",
    "halu": "d3d09b7b392f4e0a75aed80c85453cdc36e05b08cb440858c8aeaa1eddf31067",
}


def breakdown(track, path, prompt_file, root, audit):
    old = json.loads(checked(audit, AUDIT[track]))["records"]
    spec = templates(prompt_file)
    count = 0
    summary = {"previous_full_credit": Counter(), "previous_below_full_credit": Counter()}
    for i, group in enumerate(read(track, path)):
        histories = []
        for j, (_, item) in enumerate(group[1]):
            text = (root / "reader" / f"{count+j:04d}.txt").read_bytes().decode()
            prefix, suffix = message(spec, track, item["question"], "\x00").split("\x00")
            if not text.startswith(prefix) or not text.endswith(suffix):
                raise ValueError("reader prompt changed")
            histories.append(text[len(prefix):len(text)-len(suffix)])
        for category, metrics in assess(track, group, histories):
            row = old[count]
            if (row["index"], row["group"], row["category"]) != (count, i, category):
                raise ValueError("old audit order mismatch")
            full = row["correct"] if track == "halu" else row["nugget_score"] == 1
            bucket = "previous_full_credit" if full else "previous_below_full_credit"
            summary[bucket].update(metrics)
            count += 1
    if count != len(old):
        raise ValueError("incomplete data")
    return summary


if __name__ == "__main__":
    print(json.dumps(breakdown(sys.argv[1], *map(Path, sys.argv[2:])), indent=2, sort_keys=True))

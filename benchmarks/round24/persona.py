"""Validate on isolated users or complete a single pinned OmniMemEval replay."""
import argparse
import asyncio
from collections import defaultdict
import gzip
import json
from pathlib import Path

from client_factory import iter_batches
from harness import run
from benchmarks.round24.fit import example, rows
from benchmarks.round24.preference import Reader
from benchmarks.thread_index import ThreadIndex


def validate(root, reader):
    groups = defaultdict(list)
    for row in rows(root, "val"):
        if int(row["persona_id"]) % 10 == 0:
            groups[row["chat_history_32k_link"]].append(example(row))
    if len(groups) != 78 or sum(map(len, groups.values())) != 225:
        raise ValueError("changed validation split")
    full, empty, changed = 0, 0, 0
    for link, group in groups.items():
        with gzip.open(root / "history" / (Path(link).name + ".gz")) as f:
            turns = json.load(f)["chat_history"]
        sessions = [[m for m in batch if m["role"] != "system" and m["content"].strip()]
                    for batch in iter_batches(turns)]
        sessions = [s for s in sessions if s]
        with ThreadIndex(sessions, [""] * len(sessions)) as index:
            for q, options, gold in group:
                with_history = int(reader.scores(q, options, index.search(q)).argmax())
                without = int(reader.scores(q, options, []).argmax())
                full += with_history == gold
                empty += without == gold
                changed += with_history != without
    print(json.dumps(dict(total=225, people=78, with_history=full, empty_history=empty,
                          changed=changed), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    reader = Reader(args.model)
    if args.replay:
        asyncio.run(run.replay(args.root.resolve(), args.replay.resolve(), reader))
    else:
        validate(args.root, reader)

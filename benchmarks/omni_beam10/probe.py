"""Independent generated history with source spans. No public data."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

from benchmarks.omni_beam10.selector import Selector
from benchmarks.omni_beam10.synthetic import generate


def run():
    sessions, dates, tests = generate()
    methods = ("baseline", "compact", "extended")
    sizes = {m: [] for m in methods}
    records = defaultdict(lambda: defaultdict(Counter))
    digests = {m: hashlib.sha256() for m in methods}
    excerpts = defaultdict(Counter)
    index = Selector(sessions, dates)
    try:
        for query, targets, kind in tests:
            stages = []
            index._search(query, lambda lines, table: stages.append((lines, table)))
            for key, value in stages[1][1].items():
                row = json.loads(value)
                if [row["turn"], row["role"], row["content"]] != json.loads(stages[2][1][key]):
                    raise ValueError("compact evidence changed")
            if not stages[0][1].items() <= stages[1][1].items():
                raise ValueError("prior content lost")
            for name, (lines, table), limit in zip(methods, stages, (38000, 98000, 104000), strict=True):
                raw = "\n".join(lines).encode()
                if len(raw) > limit:
                    raise ValueError("budget exceeded")
                digests[name].update(hashlib.sha256(raw).digest())
                sizes[name].append(len(raw))
                for (sid, pos), serialized in table.items():
                    turn = json.loads(serialized)
                    if isinstance(turn, list):
                        turn = dict(turn=turn[0],role=turn[1],content=turn[2])
                    original = sessions[sid][pos]
                    if turn["role"] != original["role"] or turn["turn"] != pos+1:
                        raise ValueError("incorrect attribution")
                    if turn["content"] != original["content"]:
                        excerpts[name]["excerpt"] += 1
                        if turn["content"].strip("…") not in original["content"]:
                            raise ValueError("unattributed excerpt")
                    else:
                        excerpts[name]["whole"] += 1
                emitted = [(b["date"], t[0], t[2]) if isinstance(t, list) else (b["date"], t["turn"], t["content"])
                           for b in map(json.loads, lines) for t in b["turns"]]
                actual = [(d, p, s) for date, pos, content in emitted for d, p, s in targets
                          if d == date and p == pos and s in content]
                if len(actual) != len(set(actual)) or not targets:
                    raise ValueError("invalid spans")
                for label in ("overall", kind):
                    records[label][name].update(dict(questions=1, targets=len(targets), retained=len(actual),
                                                      complete=int(list(targets) == actual)))
    finally:
        index.close()
    return dict(messages=sum(map(len, sessions)), blocks=len(dates), result=records, excerpts=excerpts,
                digest={k: h.hexdigest() for k, h in digests.items()},
                size={name: dict(total=sum(values), maximum=max(values)) for name, values in sizes.items()})


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))

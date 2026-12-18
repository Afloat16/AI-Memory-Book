"""Validate round trips on a JSONL stream without exporting raw event data."""
import collections
import json
import pathlib
import sys

from ledger import render, restore


def check(path, domain):
    stats = collections.Counter()
    for line in pathlib.Path(path).open(encoding="utf-8"):
        row = json.loads(line)
        if row["domain"].upper() != domain.upper():
            continue
        pairs = [(p["action"], p["observation"]) for p in row["trajectory"]]
        encoded = render(pairs)
        if restore(encoded) != pairs:
            raise ValueError("round-trip mismatch")
        data = json.loads(encoded)
        raw = json.dumps([[i, a, o] for i, (a, o) in enumerate(pairs)],
                         separators=(",", ":"), ensure_ascii=False)
        stats["records"] += 1
        stats["steps"] += len(pairs)
        stats["inventory_commands"] += len(data["inventory"])
        stats["take_from"] += sum(map(len, data["take_from"].values()))
        stats["move_to"] += sum(map(len, data["move_to"].values()))
        stats["suffixes"] += len(data["suffixes"])
        stats["suffix_uses"] += sum(len(r) == 4 for r in data["events"])
        stats["plain_event_bytes"] += len(raw.encode())
        stats["ledger_bytes"] += len(encoded.encode())
        stats["smaller_records"] += len(encoded.encode()) < len(raw.encode())
    if not stats["records"]:
        raise ValueError("no matching domain")
    return {"domain": domain, **stats}


if __name__ == "__main__":
    print(json.dumps(check(*sys.argv[1:]), indent=2))

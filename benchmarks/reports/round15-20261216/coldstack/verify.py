"""Compare fresh single-system development runs against the #36 four-system receipt."""

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FOUR = "254d011b24328f5c3b709e357f6cbab897a870ccbeaab689f4f101785aedda89"
NAME = "AI-Memory-Book"


def load(path, *, four=False):
    data = json.loads(path.read_bytes())
    checksums = data["checksums"]
    result = checksums.pop("results_sha256")
    canonical = json.dumps(data, sort_keys=True, indent=2, ensure_ascii=True) + "\n"
    if result != hashlib.sha256(canonical.encode()).hexdigest() or (
        four and result != FOUR
    ):
        raise ValueError(f"{path} result checksum mismatch")
    meta = [entry for entry in data["systems"] if entry["system"] == NAME]
    if len(meta) != 1 or len(data["systems"]) != (4 if four else 1):
        raise ValueError(f"{path} wrong systems")
    rows = [row for row in data["rows"] if row["system"] == NAME]
    stable = [
        row
        for row in rows
        if row["unit"] != "milliseconds" and "latency" not in row["metric"]
    ]
    if len(stable) != 17 or len(rows) != 26:
        raise ValueError(f"{path} incomplete metrics")
    return (
        data["spec"],
        data["spec_version"],
        data["input_price_usd_per_million_tokens"],
        checksums,
        meta,
        stable,
    )


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: verify.py COLDSTACK_CHECKOUT [FRESH_SOLO_JSON ...]")
    base = Path(sys.argv[1]) / "benchmarks/memory-arena/results/leaderboard.json"
    expected = load(base, four=True)
    for path in [
        HERE / "pinned.json",
        HERE / "main.json",
        HERE / "dev.json",
        *map(Path, sys.argv[2:]),
    ]:
        if load(path) != expected:
            raise ValueError(
                f"{path} non-timing rows, inputs or system metadata changed"
            )
        print(
            f"{path.name} matched 17 non-timing rows, system metadata and test inputs"
        )


if __name__ == "__main__":
    main()

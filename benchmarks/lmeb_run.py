"""Run local MTEB LMEB retrieval tasks against the pinned public datasets."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from benchmarks.lmeb_search import metadata


def main():
    import mteb

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--snapshots", type=Path, help="offline snapshots named by task")
    parser.add_argument("--literal", action="store_true", help="literal-only control")
    parser.add_argument("--tasks", nargs="+", default=["LMEB_SciFact", "LoCoMo"])
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    cache = mteb.ResultCache(args.output)
    model = metadata(literal=args.literal).load_model()
    if not isinstance(model, mteb.SearchProtocol):
        raise TypeError("MTEB SearchProtocol mismatch")
    inputs = {}
    try:
        for name in args.tasks:
            task = mteb.get_task(name)
            desc = task.metadata.dataset
            inputs[name] = {"dataset": dict(desc)}
            if args.snapshots:
                # Change only the read location. Keep the official loader,
                # subsets, candidate restrictions, revision and scoring.
                path = (args.snapshots / name).resolve(strict=True)
                files = [path / "README.md", *sorted(path.glob("*/*.parquet"))]
                inputs[name]["sha256"] = {
                    str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in files}
                desc["path"] = str(path)
            mteb.evaluate(model, task, cache=cache, co2_tracker=False,
                          overwrite_strategy="always", show_progress_bar=False,
                          public_only=True)
    finally:
        model.close()
    (args.output / "inputs.json").write_text(json.dumps(inputs, indent=2) + "\n",
                                             encoding="utf8")


if __name__ == "__main__":
    main()

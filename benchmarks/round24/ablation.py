"""Post-run diagnostic only. Suppress all evidence without changing the fitted reader."""
import argparse
import asyncio
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from harness import run
from benchmarks.round24.preference import Reader
from benchmarks.round24.verify_persona import compare, load


class EmptyHistory(Reader):
    def scores(self, question, options, history):
        return super().scores(question, options, [])


def evaluate(root, model, queue):
    full = load(queue)
    with TemporaryDirectory() as directory:
        output = Path(directory)
        for f in [queue / "manifest.json", *(queue / f"{i}.json.gz" for i in range(run.N))]:
            shutil.copyfile(f, output / f.name)
        asyncio.run(run.replay(root.resolve(), output.resolve(), EmptyHistory(model)))
        empty = load(output)
        changes = compare(output, queue)
        changes["changed_choices"] = sum(a["answer"] != b["answer"] for a, b in zip(empty, full, strict=True))
        return dict(without_history=json.loads((output / "scores.json").read_bytes())["overall"],
                    with_history=json.loads((queue / "scores.json").read_bytes())["overall"],
                    effect_of_adding_history=changes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("root", "model", "queue"):
        parser.add_argument(name, type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    result = evaluate(args.root, args.model, args.queue)
    with args.report.open("x") as f:
        print(json.dumps(result, indent=2, sort_keys=True), file=f)

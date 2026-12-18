"""Export paired coordinates only, for an independent offline evaluator."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import sys

from benchmarks.omni_beam10.selector import Selector

def questions(serialized):
    tree = ast.parse(serialized, mode="eval").body
    for probes in tree.values:
        for probe in probes.elts:
            for key, value in zip(probe.keys, probe.values):
                if ast.literal_eval(key) == "question":
                    yield ast.literal_eval(value)
                    break

def collect(source):
    from benchmarks.omni_beam10.beam_data import conversations
    from benchmarks.omni_beam10.regenerate import normalize
    methods = ("baseline", "compact", "extended")
    sizes = {k: [] for k in methods}
    digests = {k: sha256() for k in methods}
    counts = {k: 0 for k in methods}
    n = 0
    with open("baseline.jsonl", "x") as base, open("compact.jsonl", "x") as old, open("extended.jsonl", "x") as ext:
        for record in conversations(source):
            sessions, dates = normalize(record["chat"])
            index = Selector(sessions, dates)
            try:
                for q in questions(record["probing_questions"]):
                    stages = []
                    index._search(q, lambda rows, table: stages.append((rows, table)))
                    for key, value in stages[1][1].items():
                        row = json.loads(value)
                        if [row["turn"], row["role"], row["content"]] != json.loads(stages[2][1][key]):
                            raise ValueError("compact evidence changed")
                    if not stages[0][1].items() <= stages[1][1].items():
                        raise ValueError("lost evidence")
                    for (rows, table), method, stream in zip(stages, methods, (base, old, ext), strict=True):
                        if not rows or len(rows) > 200:
                            raise ValueError("block count")
                        data = "\n".join(rows).encode()
                        sizes[method].append(len(data))
                        counts[method] += len(table)
                        digests[method].update(sha256(data).digest())
                        print(json.dumps(dict(index=n, pairs=sorted(table)),separators=(",",":")), file=stream)
                    n += 1
            finally:
                index.close()
            print(n, file=sys.stderr, flush=True)
    if n != 200:
        raise ValueError("incomplete split")
    result = {k: dict(bytes=sum(sizes[k]), maximum=max(sizes[k]), rows=counts[k], questions=n,
                      digest=digests[k].hexdigest(),
                      coordinates_sha256=sha256(Path(k+".jsonl").read_bytes()).hexdigest()) for k in methods}
    print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == "__main__":
    collect(Path(sys.argv[1]))

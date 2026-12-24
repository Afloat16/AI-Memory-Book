"""Build a private replay queue and require byte-identical Round 22 prompts."""
import argparse
import gzip
import json
from pathlib import Path
from time import perf_counter

from client_factory import iter_batches
from utils.prompts import CONTEXT_TEMPLATE
from harness import run

from benchmarks.thread_index import ThreadIndex


def prepare(root, output):
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    rows, checksum = run.source(root)
    groups = run.stream.group_rows_by_persona(rows)
    hashes, history = {}, {}
    for pid, group in groups.items():
        data = run.history(root, group)
        history[str(pid)] = run.digest(data)
        sessions = []
        for chunk in iter_batches(json.loads(data)["chat_history"]):
            turns = [m for m in chunk if m["role"] != "system" and m["content"].strip()]
            if turns:
                sessions.append(turns)
        with ThreadIndex(sessions, [""] * len(sessions)) as index:
            for i, row in group:
                q = run.search.parse_user_query(row["user_query"])
                start = perf_counter()
                context = index.search(q)
                lines = "\n".join(map(run.compact, context[:run.TOP_K]))
                ms = (perf_counter() - start) * 1000
                ctx = CONTEXT_TEMPLATE.format(memories=lines)
                raw = run.compact([ctx, ms]).encode()
                (output / f"{i}.json.gz").write_bytes(gzip.compress(raw, compresslevel=1, mtime=0))
                hashes[i] = run.digest(run.prompt(run.reconstruct(output, i, row)))
        if len(history) % 10 == 0:
            print("prepared", len(hashes), flush=True)
    ordered = [hashes[i] for i in range(run.N)]
    digest = run.digest("".join(ordered))
    if len(history) != 200 or digest != "5531d4389ccc50008eb280e394454b02302e8f7f175bfa777abd437ffcc27bbe":
        raise ValueError("prompt sequence differs from baseline")
    manifest = dict(dataset_sha256=checksum, histories=history, prompts=ordered, ordered_sha256=digest)
    (output / "manifest.json").write_text(run.compact(manifest) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.root, args.output)

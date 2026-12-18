"""Post-hoc source-ID retention for frozen BEAM-10M retrieval logs.

Input logs contain coordinates only. Run this process after both variants
have already exported their results. Never expose labels to a retriever.
"""
import ast
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys

import duckdb

SHARDS = ("31d96fd47ec56221d202e68792f26c00e49467dd4b36ee105c36ebd19ef78ad5",
          "a4f13fe25af51d57405ae41008689c31d1421377f3efde56a024b441deb2ee65")


def require(value, message):
    if not value:
        raise ValueError(message)


def flatten(node):
    if isinstance(node, (ast.List, ast.Tuple)):
        for child in node.elts:
            yield from flatten(child)
    elif isinstance(node, ast.Dict):
        for child in node.values:
            yield from flatten(child)
    elif isinstance(node, ast.Constant) and type(node.value) is int:
        yield node.value
    elif isinstance(node, ast.Constant) and node.value == "--":
        yield None
    else:
        raise ValueError("unexpected source annotation type")


def annotations(probes):
    # Parse the Python literal structurally. No eval, no access to response
    # text, instructions, rubrics, plan references or system answers.
    root = ast.parse(probes, mode="eval").body
    for tag, records in zip(root.keys, root.values, strict=True):
        for record in records.elts:
            fields = [node for k, node in zip(record.keys, record.values, strict=True)
                      if k.value == "source_chat_ids"]
            require(len(fields) <= 1, "duplicate source field")
            yield tag.value, set(flatten(fields[0])) if fields else set()


def positions(chat):
    # Reconstruct contiguous anchored blocks in the exact preparation order.
    mapping = {}
    block = -1
    for raw in chat:
        anchor = None
        first = True
        for key in sorted(raw):
            for batch in raw[key] or ():
                for turn in batch["turns"]:
                    for msg in turn if isinstance(turn, list) else [turn]:
                        day = msg.get("time_anchor")
                        if first or (day and anchor and day != anchor):
                            block += 1
                            pos = 0
                            first = False
                        anchor = day or anchor
                        mapping[block, pos] = msg["id"]
                        pos += 1
    return mapping


def labels(source):
    index, messages, blocks = 0, 0, 0
    for i, expected in enumerate(SHARDS):
        path = source / f"10M-{i:05d}-of-00002.parquet"
        with path.open("rb") as f:
            require(file_digest(f, "sha256").hexdigest() == expected, "wrong source checksum")
        with duckdb.connect(config={"threads": 1, "preserve_insertion_order": True}) as db:
            cursor = db.execute("SELECT chat, probing_questions FROM read_parquet(?)", [str(path)])
            while (row := cursor.fetchone()) is not None:
                mapping = positions(row[0])
                frequencies = Counter(mapping.values())
                messages += len(mapping)
                blocks += len(set(k[0] for k in mapping))
                probes = list(annotations(row[1]))
                require(len(probes) == 20, "unexpected probes")
                for category, truth in probes:
                    status = ("unlabeled" if not truth else
                              "partial" if None in truth else
                              "ambiguous" if any(frequencies[k] != 1 for k in truth) else "eligible")
                    yield index, category, mapping, truth, status
                    index += 1
    require((index, messages, blocks) == (200, 208696, 921), "incomplete split")


def read_log(path):
    data = path.read_bytes()
    rows = []
    for i, line in enumerate(data.splitlines()):
        item = json.loads(line)
        require(item["index"] == i and isinstance(item["pairs"], list), "incorrect row order")
        pairs = []
        for pair in item["pairs"]:
            require(isinstance(pair, list) and len(pair) == 2 and
                    all(type(v) is int and v >= 0 for v in pair), "invalid coordinate")
            pairs.append(tuple(pair))
        require(len(pairs) == len(set(pairs)), "duplicate retrieved turn")
        rows.append(pairs)
    require(len(rows) == 200, "expected all 200 queries")
    return rows, sha256(data).hexdigest()


def compare(source, paths):
    frozen = [read_log(path) for path in paths]
    counts = defaultdict(Counter)
    stats = [defaultdict(Counter) for _ in frozen]
    paired = defaultdict(Counter)
    for i, category, mapping, truth, status in labels(source):
        keys = [category, "overall"]
        for key in keys:
            counts[key][status] += 1
            if status == "eligible":
                counts[key]["targets"] += len(truth)
        sets = []
        for totals, (rows, _) in zip(stats, frozen):
            pairs = rows[i]
            require(all(pair in mapping for pair in pairs), "unmatched retrieval coordinate")
            selected = {mapping[pair] for pair in pairs}
            sets.append(selected)
            if status == "eligible":
                hits = len(selected & truth)
                for key in keys:
                    totals[key].update(dict(any=int(hits > 0), full=int(hits == len(truth)), hits=hits,
                                            recall_sum=hits / len(truth), returned=len(selected)))
        if status == "eligible" and len(sets) == 2:
            a, b = (s & truth for s in sets)
            for key in keys:
                paired[key].update(dict(gained=len(b-a), lost=len(a-b),
                                        complete_gain=int(a != truth and b == truth),
                                        complete_loss=int(a == truth and b != truth)))
    for totals in stats:
        for key, row in totals.items():
            row["macro_recall"] = row.pop("recall_sum") / counts[key]["eligible"]
            row["micro_recall"] = row["hits"] / counts[key]["targets"]
    return dict(counts=counts, runs=[dict(log_sha256=d, scores=s)
                      for (_, d), s in zip(frozen, stats)], paired=paired)


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1]), [Path(x) for x in sys.argv[2:]]),
                     indent=2, sort_keys=True))

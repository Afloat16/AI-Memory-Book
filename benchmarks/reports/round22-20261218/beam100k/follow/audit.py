"""One-pass, source-only diagnostic. No model calls, judgments, or answer keys."""
import ast
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from hashlib import sha256
import json
from multiprocessing import get_context
from pathlib import Path
import sys

import paired
import topic_cover

DATA = "c0519be25907005ba873c927c50877471d550873039d96c041554d0075a78ace"
REFERENCE = "efe1a0e70bddf34e5622a9349be65f55a82fad23fce2c927bfba235c74ad4585"
METHODS = ("paired", "topic_cover")
LIMIT = 58000


def fields(node):
    if not isinstance(node, ast.Dict):
        raise TypeError("expected a literal dictionary")
    for key, value in zip(node.keys, node.values):
        yield ast.literal_eval(key), value


def flatten(value):
    if type(value) is int:
        yield value
    elif isinstance(value, (list, dict)):
        for item in (value.values() if isinstance(value, dict) else value):
            yield from flatten(item)
    else:
        raise TypeError("unexpected source id")


def date_for(session):
    value = next(m["time_anchor"] for m in session if m["time_anchor"]).strip()
    for fmt in ("%B-%d-%Y", "%b-%d-%Y"):
        try:
            return datetime.strptime(value, fmt).strftime("%Y/%m/%d (%a) %H:%M")
        except ValueError:
            pass
    raise ValueError("unknown date")


def compact(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def inspect_conversation(record):
    chat, serialized = record
    dates = [date_for(s) for s in chat]
    sessions = [[dict(role=m["role"], content=m["content"]) for m in s] for s in chat]
    source = {m["id"]: (date, m["role"], m["content"]) for date, s in zip(dates, chat) for m in s}
    if len(source) != sum(len(s) for s in chat):
        raise ValueError("duplicate ID")
    available = Counter(source.values())
    scope = Counter(conversations=1, sessions=len(sessions), turns=len(source),
                    source_duplicate_occurrences=len(source)-len(available))
    rows = []
    index = topic_cover.EvidenceIndex(sessions, dates)
    try:
        # Parse the nested literal syntax, only evaluating the two whitelisted
        # values. Source IDs are consulted only after both contexts exist.
        for category, probes in fields(ast.parse(serialized, mode="eval").body):
            for probe in probes.elts:
                attrs = dict(fields(probe))
                q = ast.literal_eval(attrs["question"])
                outputs = (paired.build_context(q, sessions, dates, LIMIT), index.search(q, LIMIT))
                evidence, sizes, fingerprints = [], [], []
                for blocks in outputs:
                    if not blocks or len(blocks) > 200:
                        raise ValueError("unexpected context")
                    size = len(compact(blocks).encode())
                    if size > LIMIT:
                        raise ValueError("byte cap exceeded")
                    seen = Counter((b["date"], t["role"], t["content"]) for b in blocks for t in b["turns"])
                    if seen - available:
                        raise ValueError("unattributed evidence")
                    evidence.append(seen)
                    sizes.append(size)
                    fingerprints.append(sha256("\n".join(map(compact, blocks)).encode()).digest())
                scope["questions"] += 1
                ids = set()
                if "source_chat_ids" not in attrs:
                    scope["no_source_field"] += 1
                else:
                    ids.update(flatten(ast.literal_eval(attrs["source_chat_ids"])))
                    if not ids:
                        scope["empty_source_field"] += 1
                targets = Counter(source[i] for i in ids)
                hits = [sum((targets & seen).values()) for seen in evidence]
                rows.append((category, len(ids), sizes, fingerprints, hits))
    finally:
        index.close()
    return scope, rows


def check(path):
    import duckdb
    if sha256(path.read_bytes()).hexdigest() != DATA:
        raise ValueError("unexpected snapshot")
    with duckdb.connect(config={"threads": 1}) as db:
        records = db.execute("SELECT chat, probing_questions FROM read_parquet(?)", [str(path)]).fetchall()
    scope, totals = Counter(), defaultdict(Counter)
    dimensions = defaultdict(lambda: defaultdict(Counter))
    digests = {name: sha256() for name in METHODS}
    with ProcessPoolExecutor(max_workers=3, mp_context=get_context("spawn")) as workers:
        for counts, rows in workers.map(inspect_conversation, records):
            scope.update(counts)
            for dimension, n, sizes, fingerprints, hits in rows:
                for i, name in enumerate(METHODS):
                    digests[name].update(fingerprints[i])
                    for store in totals, dimensions[dimension]:
                        metric = store[name]
                        metric["questions"] += 1
                        metric["context_bytes"] += sizes[i]
                        metric["max_bytes"] = max(metric["max_bytes"], sizes[i])
                        if n:
                            metric.update(dict(eligible=1, any_source=int(hits[i]>0),
                                               all_sources=int(hits[i]==n), source_turns=n,
                                               retained_turns=hits[i]))
                if n:
                    for store in totals, dimensions[dimension]:
                        store["paired_changes"].update({
                            "complete_gained": int(hits[0] < n == hits[1]),
                            "complete_lost": int(hits[0] == n > hits[1]),
                            "any_gained": int(hits[0] == 0 < hits[1]),
                            "any_lost": int(hits[0] > 0 == hits[1]),
                            "more_turns": int(hits[0] < hits[1]),
                            "fewer_turns": int(hits[0] > hits[1]),
                        })
            print(scope["questions"], file=sys.stderr, flush=True)
    digest = {name: h.hexdigest() for name, h in digests.items()}
    return dict(data_sha256=DATA, scope=scope, result=totals, by_dimension=dimensions,
                context_digest=digest, prior_adapter_reproduced=(digest["paired"] == REFERENCE))


if __name__ == "__main__":
    result = check(Path(sys.argv[1]))
    print(json.dumps(result, indent=2, sort_keys=True))
    if not result["prior_adapter_reproduced"] or result["scope"]["questions"] != 400:
        raise ValueError("adapter parity or scope mismatch")

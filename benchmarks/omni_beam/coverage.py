"""Check old and new exact source coverage after the reader inputs are sealed.

All evaluation annotations stay outside the rankers. The old input stream is
checked against the previously published SHA-256 of context hashes.
"""
import ast
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import duckdb

from benchmarks.omni_beam import paired
from benchmarks.omni_beam.regenerate import DATA
from benchmarks.omni_beam.prepare import CONTEXT
from utils.prompts import BEAM_ANSWER_PROMPT, CONTEXT_TEMPLATE


PREVIOUS = "efe1a0e70bddf34e5622a9349be65f55a82fad23fce2c927bfba235c74ad4585"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def flatten_ids(value):
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        for x in value:
            yield from flatten_ids(x)
    elif type(value) is int:
        yield value
    else:
        raise ValueError("unrecognized source ID")


def reader_context(archive, index, question):
    left, right = BEAM_ANSWER_PROMPT.format(
        context=CONTEXT_TEMPLATE.format(memories="\x00"), question=question
    ).split("\x00")
    text = (archive / "prompts" / f"{index:04d}.txt").read_bytes().decode()
    check(text.startswith(left) and text.endswith(right), "upstream prompt mismatch")
    return text[len(left):len(text)-len(right)]


OriginalIndex = paired.SessionMemory


class Reuse:
    """One immutable in-memory index, checked against the saved stream."""
    index = None

    def __call__(self, turns, dates):
        if self.index is None:
            self.index = OriginalIndex(turns, dates)
        return self

    def __getattr__(self, name):
        return getattr(self.index, name)

    def close(self):
        pass


def audit(path, archive):
    check(sha256(path.read_bytes()).hexdigest() == DATA, "wrong split")
    table = duckdb.read_parquet(str(path))
    counts = Counter()
    history = {k: sha256() for k in ("paired", "archive")}
    dims = {}
    for row in table.fetchall():
        record = dict(zip(table.columns, row))
        sessions = record["chat"]
        dates = [datetime.strptime(s[0]["time_anchor"], "%B-%d-%Y").strftime("%Y/%m/%d (%a) %H:%M")
                 for s in sessions]
        by_source = {t["id"]: (dates[i], t["role"], t["content"])
                     for i, s in enumerate(sessions) for t in s}
        check(len(by_source) == sum(map(len, sessions)), "ambiguous source ID")
        available = Counter(by_source.values())
        probes = ast.literal_eval(record["probing_questions"])
        index = Reuse()
        for name, questions in probes.items():
            stats = dims.setdefault(name, Counter())
            for payload in questions:
                question = payload["question"]
                raw = reader_context(archive, counts["queries"], question)
                counts["queries"] += 1
                new = Counter()
                blocks = [json.loads(s) for s in raw.split("\n")]
                check(paired._size(blocks) <= 70000, "history limit")
                for block in blocks:
                    positions = [p for p, _, _ in block["turns"]]
                    check(positions == sorted(set(positions)), "out-of-order history")
                    for pos, role, text in block["turns"]:
                        if role == "assistant_excerpt":
                            check(any(dates[i] == block["date"] and pos <= len(s)
                                      and s[pos-1]["role"] == "assistant"
                                      and text.strip("…") in s[pos-1]["content"]
                                      for i, s in enumerate(sessions)), "invalid excerpt")
                            counts["excerpts"] += 1
                        else:
                            new[block["date"], role, text] += 1
                # Replay only the original retrieval. No task annotations enter it.
                with patch.object(paired, 'SessionMemory', index):
                    base = paired.build_context(question, sessions, dates)
                prior = "\n".join(json.dumps(g, ensure_ascii=False, separators=(",", ":")) for g in base)
                old = Counter((g["date"], t["role"], t["content"]) for g in base for t in g["turns"])
                check(old <= new <= available, "lost earlier complete record or changed source")
                for method, data, turns in (("paired", prior, old), ("archive", raw, new)):
                    history[method].update(sha256(data.encode()).digest())
                    counts[method + "_bytes"] += len(data.encode())
                    counts[method + "_turns"] += turns.total()
                ids = set(flatten_ids(payload.get("source_chat_ids", [])))
                if not ids:
                    counts["unmarked"] += 1
                    continue
                targets = Counter(by_source[k] for k in ids)
                for c in (stats, counts):
                    c["eligible"] += 1
                    c["targets"] += targets.total()
                    for method, turns in (("paired", old), ("archive", new)):
                        n = (turns & targets).total()
                        c[method + "_all"] += int(n == targets.total())
                        c[method + "_any"] += int(n > 0)
                        c[method + "_hits"] += n
        index.index.close()
    digests = {k: h.hexdigest() for k, h in history.items()}
    check(counts["queries"] == 400 and counts["eligible"] == 355, "incomplete diagnostic")
    check(digests["paired"] == PREVIOUS, "old input drift")
    check(digests["archive"] == CONTEXT, "reader input drift")
    return dict(totals=counts, history_sha256=digests, dimensions=dims)


if __name__ == "__main__":
    print(json.dumps(audit(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))

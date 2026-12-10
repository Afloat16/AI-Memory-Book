"""Replay AMB retrieval scoring from provider receipts, without running the provider.

Use the measured AMB environment with the same cache. Pass --amb pointing at
the AMB root and --dataset precisionmembench or legalbench-rag. The published
receipt retains coordinates and hashes, not the original contracts or queries.
This checks the supplied files against one another, not execution provenance.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import asdict
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace


SPLITS = {"precisionmembench": ("single-turn", 35, 77),
          "legalbench-rag": ("mini", 714, 776)}
CORE = "856775d4e0d7fde81fb7ccc922b9922dff2cdd7f"
HARNESS = "d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1"
FREEZE_SHA = "4ddb94377276e89b3d788db558db1ddca6e4721204746b027bbd32f68b2cbac3"
VARIANTS = {
    "passage": "32bc4af68c6d1ba3b45a34d0e34ef7f7c6520dc6e67b43509325ba60e884dd3d",
    "identity": "1c0eabbadc6bd23cfbb62443ec53414391b0ec8c6af2ccc781abe9582867e4ac",
    "subject": "ef3b272530b1b45bb03d6cf8adf054d913a925331612a1870b595bcab6d00656",
    "tagged": "784287c7ab3e31cd923d21356d42ea0d6a676c7284e931c863f19ca4ec7a7e59",
    "routed": "e172be3deee7f2788892aba572c979e58d3b968f1e54b155befc9966e4519107",
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      allow_nan=False, separators=(",", ":")).encode()


def input_digest(items):
    h = hashlib.sha256(b"[")
    for i, item in enumerate(items):
        if i:
            h.update(b",")
        h.update(encode(asdict(item)))
    h.update(b"]")
    return h.hexdigest()


def validate_sources(call, docs, q, knowledge, count, tagged, routed, identity=False):
    """Validate positions against both the ingestion order and actual source."""
    raw = call["provider_raw"]
    native = raw["native"]
    k = int(q.meta.get("retrieval_limit") or 20)
    check(call["query"] == q.query and call["user_id"] == q.user_id and
          call["k"] == k, "query or scope")
    if knowledge:
        check(k == 5 and call["filters"] == {"max_tokens": 4096}, "knowledge options")
    if routed and native is None:
        check(call["documents"] == [] and raw["selected_source_spans"] == [], "unrouted hits")
        return [], [], 0
    query = raw["passage_query"] if routed else q.query
    if identity:
        check(native["budget_chars"] == 8192, "identity budget")
        from memory_bench.memory.ai_memory_book_identity import (
            _aliases, _DELIBERATION, _heading_names, _lookup, _tags,
        )
        lookup = {}
        for source in docs.values():
            if source.user_id != q.user_id:
                continue
            check(all(t.startswith("scope:") for t in source.tags), "input tags")
            tags = _tags(source)
            if "state:current" in tags and _DELIBERATION.search(source.content):
                tags.remove("state:current")
                tags.add("state:open_question")
            aliases = _aliases(source.content)
            if aliases is None:
                tags.update(_heading_names(source.content))
            else:
                tags = {t for t in tags if not t.startswith("name:")} | aliases
            lookup[source.id] = tags
        query, accepts = _lookup(q.query, call["filters"], lookup.values())
        check(query == raw["search_query"] and raw["tag_version"] == "identity-v1", "name lookup")
    check(native["query"] == query.strip(), "passage query")
    check(len(native["results"]) <= k and len(native["context"]) ==
          native["context_chars"] <= native["budget_chars"], "native bounds")
    if knowledge and not routed:
        check(native["tokenizer"] == "cl100k_base" and
              count(native["context"]) == native["context_tokens"] <=
              native["budget_tokens"] == 4096, "native token budget")
    elif not tagged and not routed:
        check(call["filters"] is None, "unexpected tag filtering")
    ukey = "amb_" + digest(json.dumps(q.user_id, ensure_ascii=False).encode())
    expected = []
    seen = set()
    target = 4096 // max(1, len(native["results"]))
    routed_session = None
    for hit in native["results"]:
        refs = hit["source_refs"]
        if routed and routed_session is None:
            routed_session = refs[0]["session_id"]
            ordinal = int(routed_session.removeprefix("document-")) + 1
            ukey = "amb_" + digest(json.dumps(str(ordinal)).encode())
        if routed:
            check(routed_session == refs[0]["session_id"], "multiple routed documents")
        check(refs and all(r["project"] == ukey and r["session_id"] == refs[0]["session_id"]
                           and r["turn_index"] == 0 and r["message_indices"] == [0]
                           for r in refs), "citation identity")
        source = docs[refs[0]["session_id"]]
        check(source.user_id == q.user_id, "source outside caller scope")
        pieces = []
        prefix = len("USER: ")
        for r in refs:
            a, b = r["turn_start"], r["turn_end"]
            check(type(a) is int and type(b) is int and
                  0 <= a < b <= len(source.content) + prefix and
                  b - a == r["end"] - r["start"], "invalid turn citation")
            if b <= prefix:
                continue
            a, b = max(0, a - prefix), b - prefix
            if pieces and pieces[-1][1] == a:
                pieces[-1][1] = b
            else:
                pieces.append([a, b])
        if routed:
            if not pieces:
                continue
            center = (pieces[0][0] + pieces[-1][1]) // 2
            width = min(len(source.content), target * 4)
            while width:
                left = max(0, min(len(source.content) - width, center - width // 2))
                text = source.content[left:left + width]
                if count(text) <= target:
                    break
                width = width * 9 // 10
            if not width or not text.strip():
                continue
            pieces = [[left, left + width]]
            if any(s["spans"] == pieces for s, _ in expected):
                continue
            if count("\n\n".join([body for _, body in expected] + [text])) > 4096:
                break
        body = "\n\n".join(source.content[a:b] for a, b in pieces)
        if not body.strip() or (not knowledge and source.id in seen):
            continue
        seen.add(source.id)
        expected.append(({"document_id": source.id, "page_id": hit["id"], "spans": pieces}, body))
    if knowledge:
        while expected and count("\n\n".join(body for _, body in expected)) > 4096:
            expected.pop()
    returned = call["documents"]
    selected = raw["selected_source_spans"]
    check(len(selected) == len(returned) <= k, "source count")
    if identity:
        check(selected == [s for s, _ in expected if accepts(lookup[s["document_id"]])],
              "name-filtered source selection")
    if not tagged:
        check(selected == [s for s, _ in expected], "native source selection")
    remaining = iter(expected)
    for item, doc in zip(selected, returned):
        body = next((b for s, b in remaining if s == item), None)
        check(body is not None and body == doc["content"] and
              doc["user_id"] == q.user_id and doc["id"] == item["document_id"] and
              doc["source_ids"] == [doc["id"]], "source text, ID or native ordering")
    tokens = count("\n\n".join(d["content"] for d in returned))
    check(not knowledge or tokens <= 4096, "returned token budget")
    return returned, selected, tokens


class PassageReplay:
    """Rebuild the scoped directory. Independently bound every returned interval."""

    def __init__(self, docs):
        import sqlite3
        from memory_book.token_budget import TokenCounter
        self.db = sqlite3.connect(":memory:")
        self.counter = TokenCounter("cl100k_base")
        self.db.execute("CREATE VIRTUAL TABLE works USING fts5(heading,body,scope UNINDEXED)")
        self.db.executemany("INSERT INTO works VALUES (?,?,?)",
                            ((d.content[:4096], d.content, self.scope(d.user_id)) for d in docs))
        self.docs = docs
        self.last = None

    @staticmethod
    def scope(name):
        return "amb_" + digest(json.dumps(name, ensure_ascii=False).encode())

    def validate(self, call, q, count):
        from memory_bench.memory.ai_memory_book_passage import _index, _parts, _route, _windows
        raw = call["provider_raw"]
        check(call["query"] == q.query and call["user_id"] == q.user_id and
              call["k"] == q.meta["retrieval_limit"] == 5 and
              call["filters"] == q.meta["retrieval_filter"] == {"max_tokens": 4096}, "request")
        source, question = _parts(q.query)
        check(raw["passage_query"] == question, "passage question")
        row = _route(self.db, source, self.scope(q.user_id))
        returned, selected = call["documents"], raw["selected_source_spans"]
        check(len(returned) == len(selected) <= 5, "hit count")
        if row is None:
            check(not returned and raw["session"] is None and raw["project"] is None, "empty route")
            return [], [], 0
        doc = self.docs[row - 1]
        check(doc.user_id == q.user_id and raw["project"] == self.scope(str(row))
              and raw["session"] == f"document-{row - 1:012d}", "routed identity")
        if self.last != row:
            self.index = _index(doc.content, self.counter)
            self.last = row
        expected = _windows(doc.content, self.index, question, 5, 4096, self.counter)
        check(len(expected) == len(selected), "ranking size")
        intervals = []
        for item, hit, span in zip(selected, returned, expected, strict=True):
            (a, b), = item["spans"]
            check(type(a) is int and type(b) is int and 0 <= a < b <= len(doc.content)
                  and (a, b) == span and not any(x < b and a < y for x, y in intervals),
                  "interval bounds, order or overlap")
            check(doc.id == item["document_id"] == hit["id"] and hit["source_ids"] == [doc.id]
                  and hit["user_id"] == doc.user_id and hit["content"] == doc.content[a:b],
                  "source text or scope")
            intervals.append((a, b))
        tokens = count("\n\n".join(hit["content"] for hit in returned))
        check(tokens <= 4096, "token cap")
        return returned, selected, tokens


def score_row(ds, q, row, documents, count):
    """Reproduce RetrievalMode's rendering, then use AMB's original scorer."""
    check(row["query"] == q.query and row["gold_answers"] == q.gold_answers, "question")
    lines = [f"## Retrieved memories ({len(documents)})"]
    for i, doc in enumerate(documents, 1):
        lines.append(f"{i}. [{doc.id}] ← {doc.id}\n{doc.content}")
    context = "\n\n".join(lines)
    check(row["context"] == context and count(context) == row["context_tokens"]
          and row["answer"] == f"{len(documents)} memories retrieved", "rendered response")
    passed, reason, *score = ds.score_retrieval(q, documents)
    check(row["correct"] is passed and row["score"] == (score[0] if score else None),
          "scorer outcome")
    # Upstream iterates a set for missing IDs. Its order can differ across
    # Python processes. Preserve the original order for the display reason,
    # while checking the complete multiset of failures against replay.
    before, replay = dict(row["meta"]), dict(q.meta)
    if "failures" in replay:
        failures = before.pop("failures")
        check(sorted(failures) == sorted(replay.pop("failures")), "failure multiset")
        reason = "pass" if passed else "; ".join(failures[:4])
    check(row["judge_reason"] == reason and encode(before) == encode(replay) and
          ds.get_result_categories(q.meta) == row["category_axes"], "scoring fields")
    check(math.isfinite(row["retrieve_time_ms"]) and row["retrieve_time_ms"] >= 0,
          "invalid duration")


def aggregate(rows):
    summary = {"questions": len(rows), "correct": sum(r["correct"] for r in rows),
               "mean_score": sum(r["score"] for r in rows) / len(rows),
               "returned_items": sum(len(r["sources"]) for r in rows),
               "max_content_tokens": max(r["tokens"] for r in rows),
               "blank_skips": sum(r["blank"] for r in rows),
               "unplaced_chars": sum(r.get("unplaced_chars", 0) for r in rows)}
    for key in ("precision", "recall"):
        values = [r[key] for r in rows if r[key] is not None]
        summary["mean_" + key] = sum(values)/len(values) if values else None
        summary[key + "_n"] = len(values)
    return summary


def audit(args):
    root = args.amb.resolve()
    freeze_file = args.freeze or root / ".artifacts/ai-memory-book-20261210/input-freeze.json"
    freeze = json.loads(freeze_file.read_bytes())
    check(digest(freeze_file.read_bytes()) == args.freeze_sha and
          freeze["harness_commit"] == HARNESS and freeze["core_commit"] == CORE,
          "input freeze mismatch")
    for filename in ("runner.py", "models.py", "utils.py", "modes/retrieval.py",
                     "dataset/base.py", "dataset/knowledge.py", "dataset/knowledge_data.py",
                     "dataset/precisionmembench.py", "memory/ai_memory_book.py"):
        path = "src/memory_bench/" + filename
        check(digest((root / path).read_bytes()) == freeze["source_files"][path], path)
    check(not os.getenv("AMB_PMB_RETURN_CAP") and os.getenv("AMB_LEGALBENCH_NAMES") != "original",
          "unexpected scoring cap or original filenames")
    sys.path.insert(0, str(root / "src"))
    from memory_bench.dataset import get_dataset
    from memory_bench.models import Document
    from memory_bench.utils import count_tokens
    name = args.dataset
    ds = get_dataset(name)
    split, n_docs, n_queries = SPLITS[name]
    knowledge = name == "legalbench-rag"
    run = args.run
    base = root / "outputs" / name / run
    path = base / "retrieval" / (split + ".json")
    if path.exists():
        result = json.loads(path.read_bytes())
    else:
        path = path.with_suffix(".json.gz")
        result = json.loads(gzip.decompress(path.read_bytes()))
    provider = result["memory_provider"]
    tagged = provider in {"ai-memory-book-tagged", "ai-memory-book-identity", "ai-memory-book-subject"}
    passage = provider == "ai-memory-book-passage"
    routed = provider == "ai-memory-book-routed"
    check(provider in ({"ai-memory-book-knowledge", "ai-memory-book-routed", "ai-memory-book-passage"} if knowledge else
                        {"ai-memory-book", "ai-memory-book-tagged", "ai-memory-book-identity", "ai-memory-book-subject"}), "provider")
    variant_sha = None
    if tagged or routed or passage:
        variant = provider.removeprefix("ai-memory-book-")
        variant_file = freeze_file.parent / f"{variant}-freeze.json"
        variant_sha = digest(variant_file.read_bytes())
        check(variant_sha == VARIANTS[variant], "variant freeze")
        variant_info = json.loads(variant_file.read_bytes())
        hashes = variant_info.get("sha256", variant_info)
        check(hashes[".artifacts/ai-memory-book-20261210/input-freeze.json"] ==
              args.freeze_sha, "variant inputs")
        path_in_repo = f"src/memory_bench/memory/ai_memory_book_{variant}.py"
        check(digest((root / path_in_repo).read_bytes()) == hashes[path_in_repo], "variant source")
        if variant in ("identity", "subject"):
            if variant != "subject":
                subject = "src/memory_bench/memory/ai_memory_book_subject.py"
                check(digest((root / subject).read_bytes()) == hashes[subject], "subject implementation")
            dependency = "src/memory_bench/memory/ai_memory_book_tagged.py"
            check(digest((root / dependency).read_bytes()) == hashes[dependency], "tag implementation")
        if passage:
            dep = "src/memory_bench/memory/ai_memory_book_routed.py"
            check(digest((root / dep).read_bytes()) == hashes[dep], "directory implementation")
    logfile = (base / "_store" / split / "all" /
               ("ai-memory-book-tagged-retrieval.jsonl" if tagged else "ai-memory-book-retrieval.jsonl"))
    docs = ds.load_documents(split)
    qs = ds.load_queries(split)
    inputs = freeze["datasets"][name]
    for key, items in (("documents", docs), ("queries", qs)):
        check(input_digest(items) == inputs[key + "_sha256"], key)
    check(len(docs) == n_docs and len(qs) == n_queries and
          len({q.id for q in qs}) == n_queries and
          len({(d.user_id, d.id) for d in docs}) == n_docs, "input counts")
    replay = PassageReplay(docs) if passage else None
    by_session = {f"document-{i:012d}": d for i, d in enumerate(docs)}
    expected = dict(dataset=name, split=split, category=None, oracle=False, run_name=run,
                    mode="retrieval", answer_llm=None, judge_llm=None, score_type=ds.score_type,
                    total_queries=n_queries, ingested_docs=n_docs)
    check(all(result[k] == v for k, v in expected.items()), "summary headers")
    results = result["results"]
    check([row["query_id"] for row in results] == [q.id for q in qs], "missing, duplicate or reordered query")
    groups = defaultdict(list)
    per_question = []
    with logfile.open(encoding="utf-8") as stream:
        for q, row in zip(qs, results):
            try:
                blank = not q.query.strip()
                if blank:
                    returned, selected, tokens = [], [], 0
                    check(row["retrieve_time_ms"] == 0, "blank retrieval")
                else:
                    call = json.loads(next(stream))
                    if tagged:
                        check(call["filters"] == ds.retrieval_filter(q), "tag request")
                    if passage:
                        returned, selected, tokens = replay.validate(call, q, count_tokens)
                    else:
                        returned, selected, tokens = validate_sources(call, by_session, q, knowledge,
                                                                     count_tokens, tagged, routed,
                                                                     provider == "ai-memory-book-identity")
                score_row(ds, q, row, [Document(**d) for d in returned], count_tokens)
                receipt = dict(query_id=q.id, correct=row["correct"], blank=blank,
                               score=row["score"] if knowledge else int(row["correct"]),
                               tokens=tokens, response_sha256=digest(encode(returned)),
                               sources=[[s["document_id"], s["spans"]] for s in selected])
                if knowledge:
                    receipt.update(precision=q.meta["metrics"]["precision@5"], recall=row["score"],
                                   unplaced_chars=q.meta["unplaced_chars"], group=q.meta["group"])
                else:
                    receipt.update(precision=q.meta["retrieval_precision"], recall=q.meta["retrieval_recall"],
                                   group=q.meta["pass_type"])
                groups[receipt["group"]].append(receipt)
                per_question.append(receipt)
            except Exception as exc:
                raise ValueError(f"{name}/{q.id} failed audit: {exc}") from exc
        check(next(stream, None) is None, "unmatched provider calls")
    overall = aggregate(per_question)
    check(result["accuracy"] == overall["mean_score"] and result["correct"] == overall["correct"],
          "main metric")
    extras = ds.summary_metrics([SimpleNamespace(**row) for row in results]) or {}
    for key, val in extras.items():
        check(result[key] == val, key)
    for key in ("retrieve_time_ms", "context_tokens"):
        check(result["avg_" + key] == round(sum(r[key] for r in results)/n_queries, 1), key)
    summary = dict(schema="amb-source-audit-v1", dataset=name, split=split, run=run,
                   provider=provider, documents=n_docs, score_type=ds.score_type, overall=overall,
                   groups={key: aggregate(rows) for key, rows in groups.items()},
                   official_extra_metrics=extras, freeze_sha256=args.freeze_sha,
                   variant_freeze_sha256=variant_sha,
                   result_sha256=digest(path.read_bytes()), calls_sha256=digest(logfile.read_bytes()),
                   auditor_sha256=digest(Path(__file__).read_bytes()))
    if knowledge:
        summary["precision_basis"] = "mean of AMB per-query precision@5 rounded to four decimals"
    directory = args.output / name / run
    directory.mkdir(parents=True, exist_ok=True)
    data = b"".join(encode(x) + b"\n" for x in per_question)
    (directory / "questions.jsonl.gz").write_bytes(gzip.compress(data, mtime=0))
    summary["questions_jsonl_sha256"] = digest(data)
    (directory / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--amb", type=Path, default=Path("../agent-memory-benchmark"))
    parser.add_argument("--dataset", choices=SPLITS, required=True)
    parser.add_argument("--run", default="ai-memory-book-native")
    parser.add_argument("--freeze", type=Path)
    parser.add_argument("--freeze-sha", default=FREEZE_SHA)
    parser.add_argument("--output", type=Path, default=Path(".artifacts/amb-audit"))
    audit(parser.parse_args())

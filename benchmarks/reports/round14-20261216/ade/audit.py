"""Read pinned public reports and replay only the provenance of door hits."""

from __future__ import annotations

import argparse
import json
import math
import os
import runpy
import subprocess
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

UPSTREAM = "02784f2b66ee4b1632850fd0142fa6c64c5ccaac"
CANDIDATE = "72e184f0a5dade4549d17254aac91077b2784212"
PROVIDER = "49d37db58b62ff2ef0e165b1b4e89fa4419a7ddb"
ROUND13 = "8c3d4ea624ae8f1200cdfcda9416713450d9bbbd"
SOURCE_TREE = "b6f46d12c444eb1fe8fa1cc39e2b51f147008dad"
NAME = "AI-Memory-Book"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_bytes())


def git(path, *args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", "-C", str(path), *args], text=True
    ).strip()


def verify_files(root, files):
    for name, expected in files.items():
        path = (root / name).resolve()
        check(path.is_relative_to(root), "path escapes checkout")
        check(sha256(path.read_bytes()).hexdigest() == expected, name)


def verify(upstream, candidate, provider, folder):
    for path, allowed in (
        (upstream, [UPSTREAM]),
        (candidate, [CANDIDATE]),
        (provider, [PROVIDER, ROUND13]),
    ):
        check(
            git(path, "rev-parse", "HEAD") in allowed, f"wrong revision in {path.name}"
        )
        check(
            not git(path, "status", "--porcelain", "-uno"),
            f"dirty checkout {path.name}",
        )
    check(
        git(provider, "rev-parse", "HEAD:src/memory_book") == SOURCE_TREE,
        "provider tree",
    )
    manifest = read(folder / "provenance.json")
    check(
        manifest["provider_commit"] == PROVIDER
        and manifest["upstream_commit"] == UPSTREAM,
        "manifest pins",
    )
    plan = manifest["reproduction"]
    verify_files(upstream, plan["upstream_sources"])
    verify_files(upstream, plan["public_inputs"])
    verify_files(candidate, plan["candidate_sources"])
    verify_files(provider / "src/memory_book", plan["provider_sources"])
    files = {x["file"]: x["sha256"] for x in manifest["report_files"]}
    check(len(files) == 12, "expected six JSON and Markdown pairs")
    verify_files(candidate, files)


def simulate(folder):
    from adebench import repeats, site

    original = site.board_rows(site.loaded())
    check(
        len(original) == 18 and all(m["name"] != NAME for m in original),
        "unexpected baseline",
    )
    candidate = {"name": NAME}
    for prefix, suffix in (("q", ""), ("", "_public2")):
        reference = read(folder / f"reference{suffix}.json")
        rep = read(folder / f"repeats{suffix}.json")
        runs = [read(folder / name) for name in rep["files"]]
        summary = repeats.summarize(runs)
        check(
            len(runs) == 3 and all(rep[k] == v for k, v in summary.items()),
            "repeat mismatch",
        )
        check(reference == read(folder / rep["reference_file"]), "reference mismatch")
        check(
            all(x["config"]["door"] == "current-snapshot" for x in runs), "mixed doors"
        )
        candidate["d" + prefix] = reference
        candidate["rep" + prefix] = rep
    simulated = site.board_rows([*site.loaded(), candidate])
    by_name = {m["name"]: m for m in simulated}
    check(len(by_name) == len(original) + 1, "duplicate entry")
    return {
        "quick_rows_before": len(original),
        "quick_rows_with_candidate": len(simulated),
        "minimum_tie_band_points": repeats.PROBE,
        "leader_quick_mean": original[0]["core_mean"],
        "candidate_quick_mean": by_name[NAME]["core_mean"],
        "candidate_public2_unranked_mean": by_name[NAME]["p2_core"],
        "simulated_first_group_only": [m["name"] for m in simulated if m["rank"] == 1],
    }


def provenance(split, upstream, payloads):
    from memory_book import MemoryBook
    from memory_book.current_snapshot import recall

    folder = upstream / "sets" / split
    world = read(folder / "world.json")
    project = "adebench-memory"
    sources = list(payloads(world, project))
    kinds = [
        key
        for key in ("cards", "facts", "corrections", "aliases", "episodes")
        for _ in world[key]
    ]
    origin = {}
    for src, kind in zip(sources, kinds, strict=True):
        # Record only dates actually supplied before the engine adds any write time.
        origin[src["session_id"]] = (kind, bool(src.get("created_at")))
    counts = Counter()
    questions = [q["question"] for q in read(folder / "cases/questions.json")]
    with MemoryBook(":memory:") as book:
        for src in sources:
            book.ingest(src)
        for question in questions:
            for hit in recall(book, question, project=project)["results"]:
                (session,) = {ref["session_id"] for ref in hit["source_refs"]}
                kind, dated = origin[session]
                if kind != "episodes":
                    counts[kind, dated] += 1
    total = counts.total()
    return {
        "door_questions": len(questions),
        "semantic_occurrences": total,
        "explicit_source_date": sum(n for (_, dated), n in counts.items() if dated),
        "required_at_95_percent": math.ceil(0.95 * total),
        "undated": {
            key: counts[key, False]
            for key in ("cards", "facts", "aliases", "corrections")
        },
        "missing_phone_prefix_in_world": "+39" not in json.dumps(world)
        if split == "quick"
        else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("upstream", "candidate", "provider"):
        parser.add_argument(name, type=lambda path: Path(path).resolve())
    args = parser.parse_args()
    folder = args.candidate / "examples/ai_memory_book_report"
    verify(args.upstream, args.candidate, args.provider, folder)
    sys.path[:0] = [str(args.upstream), str(args.provider / "src")]
    os.environ["MEMORY_BOOK_TEXT_BACKEND"] = "native"
    from memory_book._text_backend import BACKEND_NAME

    check(BACKEND_NAME == "native", "build native extension first")
    result = {
        "scope": "Local counterfactual. No registration, private run or organizer-confirmed rank.",
        "upstream": UPSTREAM,
        "candidate": CANDIDATE,
        "provider_commit_in_reports": PROVIDER,
        "provider_source_tree": SOURCE_TREE,
        "simulation": simulate(folder),
    }
    payloads = runpy.run_path(
        str(args.candidate / "examples/ai_memory_book_import.py")
    )["payloads"]
    result["date_provenance"] = {
        s: provenance(s, args.upstream, payloads) for s in ("quick", "public2")
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

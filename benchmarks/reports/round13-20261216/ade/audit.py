"""Offline audit of both public comparisons. No benchmark import or network."""

from __future__ import annotations

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REFERENCE = HERE / "reference-pair"
WEIGHTS = {"door": 25, "updates": 10, "time": 10, "abstention": 10}
SCHEDULE = [(s, i) for s in ("quick", "public2") for i in (1, 2, 3)]


def check(condition, description):
    if not condition:
        raise ValueError(description)


def read(path):
    return json.loads(path.read_bytes())


def verify(root, hashes):
    for name, expected in hashes.items():
        path = (root / name).resolve()
        check(path.is_relative_to(root.resolve()), name)
        check(sha256(path.read_bytes()).hexdigest() == expected, name)


def score(report, split, expected):
    cfg = report["config"]
    check(
        cfg["cases"] == f"sets/{split}/cases"
        and cfg["write_back"]
        and cfg["updates_probe"]
        and cfg["sections"] == list(WEIGHTS),
        "scope",
    )
    sections = {s["name"]: s for s in report["sections"] if s["counts"]}
    sizes = {
        "door": 8 if split == "quick" else 24,
        "updates": 3,
        "time": 6,
        "abstention": 4 if split == "quick" else 12,
        "write_back": 2,
    }
    check(sections.keys() == sizes.keys(), "section set")
    for name, n in sizes.items():
        section = sections[name]
        cases = section["cases"]
        counts = Counter(c["status"] for c in cases)
        check(
            len(cases) == n
            and counts == Counter(section["counts"])
            and set(counts) <= {"PASS", "FAIL"},
            name,
        )
    check(all(sections[k]["weight"] == v for k, v in WEIGHTS.items()), "weights")
    # As in upstream site.core, round each section before the sum.
    total = round(
        sum(round(sections[k]["score"] * v, 1) for k, v in WEIGHTS.items()), 1
    )
    check(
        report["measured_weight"] == 55 and report["total"] == total == expected,
        "points",
    )
    return sections


def main():
    summary = read(HERE / "paired/summary.json")
    verify(ROOT, summary["sha256"])
    runs = {r["name"]: r for r in summary["runs"]}
    check(len(runs) == len(summary["runs"]) == 12, "development cohort")
    hashes = read(REFERENCE / "SHA256.json")
    verify(REFERENCE, hashes)
    expected = read(REFERENCE / "comparison.json")
    spec = read(REFERENCE / "adapter/examples/ai_memory_book_report/provenance.json")
    check(
        spec["provider_commit"] == expected["provider"]
        and spec["upstream_commit"] == expected["evaluator"] == summary["evaluator"],
        "versions",
    )
    plan = spec["reproduction"]
    verify(REFERENCE / "adapter", plan["candidate_sources"])
    verify(ROOT / "src/memory_book", plan["provider_sources"])
    raw_hashes = {Path(row["file"]).name: row["sha256"] for row in spec["report_files"]}
    check(len(raw_hashes) == 12, "reference file count")
    changes = {}
    aggregate = Counter()
    diagnostic = Counter()
    for split, trial in SCHEDULE:
        target = 50.2 if split == "quick" else 53.3
        case_sets = set()
        for arm in ("snapshot", "anchor"):
            name = f"{arm}-{split}-{trial}"
            record = runs[name]
            folder = HERE / "paired" / name
            verify(
                folder,
                {
                    f"{key}.json": record[f"{key}_sha256"]
                    for key in ("report", "import")
                },
            )
            obj = read(folder / "report.json")
            case_sets.add(obj["config"]["cases_hash"])
            sections = score(
                obj,
                split,
                target if arm == "snapshot" else (40.4 if split == "quick" else 43.5),
            )
            check(
                record["counts"] == {k: v["counts"] for k, v in sections.items()}
                and record["core"] == obj["total"]
                and record["export_preserved"],
                name,
            )

        pair = []
        for arm, door in [("native", "recall"), ("current", "current-snapshot")]:
            base = REFERENCE / arm
            folder = base / f"{split}-trial{trial}"
            meta = read(folder / "execution.json")
            check(
                (meta["set"], meta["trial"]) == (split, trial)
                and meta["import"]["exit_code"] == meta["evaluation"]["exit_code"] == 0,
                arm,
            )
            (report,) = (folder / "reports").glob("*.json")
            check(report == base / meta["report"], arm)
            verify(base, {meta["report"]: meta["report_sha256"]})
            if arm == "current":
                for file in (report, report.with_suffix(".md")):
                    check(
                        sha256(file.read_bytes()).hexdigest()
                        == raw_hashes.pop(file.name),
                        str(file),
                    )
            obj = read(report)
            check(
                obj["config"]["door"] == door
                and obj["total"] == meta["core"]["points"],
                door,
            )
            case_sets.add(obj["config"]["cases_hash"])
            pair.append(
                score(
                    obj,
                    split,
                    target
                    if arm == "current"
                    else (37.9 if split == "quick" else 38.8),
                )
            )
        check(len(case_sets) == 1, "case inputs differ")
        for name in pair[0]:
            counts = changes.setdefault(split, {}).setdefault(name, Counter())
            for a, b in zip(
                pair[0][name]["cases"], pair[1][name]["cases"], strict=True
            ):
                # The time test labels include runtime measurements.
                if name != "time":
                    check(a["case"] == b["case"], f"{split} {name} case order")
                key = f"{a['status']}_to_{b['status']}"
                counts[key] += 1
                (diagnostic if name == "write_back" else aggregate)[key] += 1
    check(not raw_hashes and changes == expected["status_transitions"], "comparison")
    print("24 reports, 2 comparisons, all recorded checksums and Core totals verified")
    print("Default to snapshot", dict(aggregate))
    print("Unscored write-back", dict(diagnostic))


if __name__ == "__main__":
    main()

"""Check all six exposed-suite runs offline. Requires AI-Memory-Book on PYTHONPATH."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from memory_book.preference_ledger import verify_events

ROOT = Path(__file__).resolve().parent
FIELDS = (
    "sequence",
    "operation",
    "fact_key",
    "memory_id",
    "supersedes_id",
    "recorded_at",
    "previous_hash",
    "event_hash",
)


def require(condition, label):
    if not condition:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def rows(folder, name):
    return [
        json.loads(line) for line in (folder / f"{name}.jsonl").read_text().splitlines()
    ]


def read_run(folder):
    manifest = json.loads((folder / "run_manifest.json").read_bytes())
    names = ["run_manifest.json", *manifest["output_files"]]
    require(
        set(names)
        == {
            "run_manifest.json",
            "target_manifest.yaml",
            "timings.jsonl",
            "transcript.jsonl",
            "memory_snapshots.jsonl",
            "retrieval_events.jsonl",
            "checks.jsonl",
            "scorecard.json",
            "auditability_scorecard.json",
        },
        "files",
    )
    score = json.loads((folder / "scorecard.json").read_bytes())
    matrix = json.loads((folder / "auditability_scorecard.json").read_bytes())
    checks = rows(folder, "checks")
    require(score["suite"] == matrix["suite"] == "seven_sins_v0_1", "suite")
    require(
        score["target"]["id"] == matrix["target"]["id"] == "ai_memory_book_local",
        "target",
    )
    require(all(c["passed"] is True for c in checks), "check failure")
    require(
        len(checks) == score["overall"]["passed"] == score["overall"]["total"] == 33,
        "checks",
    )
    for key, group in [("scenarios", "scenario_id"), ("categories", "category")]:
        counts = Counter(c[group] for c in checks)
        require(len(counts) == len(score[key]) == 5, key)
        for category, count in counts.items():
            bucket = score[key][category]
            require(count == bucket["passed"] == bucket["total"], category)
    require(
        manifest["scenario_count"] == score["scenario_overall"]["passed"] == 5,
        "scenarios",
    )
    require(len(matrix["dimensions"]) == 6, "dimension count")
    require(
        all(d["score"] == d["max_score"] == 3 for d in matrix["dimensions"].values()),
        "dimension",
    )
    require(
        matrix["overall"]["points"] == matrix["overall"]["possible"] == 18, "matrix"
    )

    messages = rows(folder, "transcript")
    transcripts = []
    lookups = {}
    for turn in messages:
        key = turn["subject_id"], turn["session_id"]
        require(key not in lookups, "this suite expects one turn per session")
        lookups[key] = turn
        transcripts.append({k: v for k, v in turn.items() if k != "created_at"})
    operations = defaultdict(dict)
    seen = {}
    for snapshot in rows(folder, "memory_snapshots"):
        subject = snapshot["subject_id"]
        key = subject, snapshot["session_id"]
        require(key in lookups and key not in seen, "missing or duplicate session")
        seen[key] = {}
        for record in snapshot["records"]:
            event = {k: record[k] for k in FIELDS}
            number = event["sequence"]
            chain = operations[subject]
            require(chain.setdefault(number, event) == event, "inconsistent event")
            if event["operation"] == "delete":
                require(
                    record["status"] == "deleted" and record["content"] == "",
                    "tombstone",
                )
            else:
                origin = lookups[subject, record["source_session_id"]]
                require(record["content"] == origin["user"].strip(), "source text")
                require(
                    record["source_turn_id"] == "t" + str(origin["turn_index"]), "turn"
                )
                seen[key][event["memory_id"]] = record
    require(len(lookups) == len(seen) == 14 and len(operations) == 5, "coverage")
    counts = Counter()
    for entries in operations.values():
        events = [entries[n] for n in sorted(entries)]
        require(verify_events(events, head=events[-1]["event_hash"]), "event chain")
        live = {}
        for event in events:
            operation = event["operation"]
            counts[operation] += 1
            field = event["fact_key"]
            prior = live.pop(field, None)
            require((prior is None) == (operation == "put"), "operation")
            require(event["supersedes_id"] == prior, "version link")
            if operation != "delete":
                live[field] = event["memory_id"]
    require(counts == {"put": 5, "replace": 1, "delete": 1}, "operation totals")
    queries = rows(folder, "retrieval_events")
    require(len(queries) == 6, "query count")
    for event in queries:
        key = event["subject_id"], event["session_id"]
        turn = lookups[key]
        require(event["query_sha256"] == digest(turn["user"].strip().encode()), "query")
        require(
            [c["memory_id"] for c in event["candidates"]] == event["memory_ids"],
            "order",
        )
        for candidate in event["candidates"]:
            record = seen[key][candidate["memory_id"]]
            require(candidate["score"] > 0 and candidate["source_refs"], "hit")
            for ref in candidate["source_refs"]:
                require(ref["session_id"] == record["fact_key"], "session")
                require(
                    ref["project"] == "preferences" and ref["message_indices"] == [0],
                    "source",
                )
                text = "USER: " + record["content"]
                require(
                    text in turn["assistant"]
                    and ref["turn_start"] == 0
                    and ref["turn_end"] == len(text),
                    "span",
                )
    matrix.pop("generated_at")
    stable = [
        score,
        matrix,
        transcripts,
        [{k: v for k, v in c.items() if k != "actual"} for c in checks],
    ]
    return {
        "stable_sha256": digest(json.dumps(stable, sort_keys=True).encode()),
        "files": {name: digest((folder / name).read_bytes()) for name in names},
    }


def audit(folder):
    data = {
        f"{backend}-{i}": read_run(folder / f"{backend}-{i}")
        for backend in ("native", "python")
        for i in range(1, 4)
    }
    require(len({run["stable_sha256"] for run in data.values()}) == 1, "runs diverged")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fresh", type=Path, nargs="?")
    args = parser.parse_args()
    saved = audit(ROOT / "runs")
    require(
        saved == json.loads((ROOT / "hashes.json").read_bytes()),
        "saved evidence changed",
    )
    if args.fresh:
        extra = audit(args.fresh)
        require(
            extra["native-1"]["stable_sha256"] == saved["native-1"]["stable_sha256"],
            "drift",
        )
    print(
        "Six saved runs verified"
        + (" and six fresh runs reproduced" if args.fresh else "")
    )

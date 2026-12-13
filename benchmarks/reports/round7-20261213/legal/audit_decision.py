"""Independently reconstruct the decision from all archived development rows."""
from collections import defaultdict
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import statistics

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rows(path):
    return [json.loads(line) for line in gzip.decompress(path.read_bytes()).splitlines()]


def main():
    plan = json.loads((HERE / "plan.json").read_bytes())
    result = json.loads((HERE / "development/summary.json").read_bytes())
    require(result["plan_sha256"] == sha(HERE / "plan.json"), "Plan identity mismatch")
    require((HERE / "PLAN-SHA256").read_text().split()[0] == sha(HERE / "plan.json"), "Pre-run digest mismatch")
    for path, expected in plan["source_hashes"].items():
        require(sha(ROOT / path) == expected, "Source changed: " + path)
    historical = load_rows(ROOT / "benchmarks/reports/round4-20261211/legalbench-rag/aliases-development/queries.jsonl.gz")
    baseline = load_rows(HERE / "development/baseline/queries.jsonl.gz")
    require(baseline == historical and len(baseline) == 267, "Baseline row identity failed")
    records = {}
    for name in ["baseline", *plan["policies"]]:
        path = HERE / "development" / name / "queries.jsonl.gz"
        actual = load_rows(path)
        require([r["id"] for r in actual] == [r["id"] for r in baseline], "Input IDs/order changed")
        require(all(r["route"] == b["route"] and r["group"] == b["group"] for r, b in zip(actual, baseline)), "Source/group changed")
        require(all(len(r["spans"]) <= 5 and r["tokens"] <= 4096 for r in actual), "Recorded budget failure")
        groups = defaultdict(list)
        for row in actual:
            groups[row["group"]].append(row["score"])
        score = statistics.mean(r["score"] for r in actual)
        group_scores = {g: statistics.mean(v) for g, v in groups.items()}
        expected = result["results"][name]
        require(score == expected["score"], "Mean differs")
        require(all(v == expected["groups"][g]["score"] for g, v in group_scores.items()), "Group mean differs")
        deltas = [r["score"] - b["score"] for r, b in zip(actual, baseline)]
        paired = {"wins": sum(d > 1e-12 for d in deltas), "losses": sum(d < -1e-12 for d in deltas),
                  "ties": sum(abs(d) <= 1e-12 for d in deltas), "mean_delta": statistics.mean(deltas)}
        require(paired == expected["paired_vs_v2"], "Paired counts differ")
        loss_rows = [{"id": r["id"], "group": r["group"], "before": b["score"], "after": r["score"], "delta": d}
                     for r, b, d in zip(actual, baseline, deltas) if d < -1e-12]
        fails = [g for g, v in group_scores.items() if v < result["results"]["baseline"]["groups"][g]["score"] - 1e-12]
        records[name] = {"rows_sha256": sha(path), "mean": score, "paired": paired,
                         "regressed_groups": fails, "loss_rows": loss_rows,
                         "eligible": name != "baseline" and score > result["results"]["baseline"]["score"] + 1e-12 and not fails}
    eligible = [n for n in plan["policies"] if records[n]["eligible"]]
    chosen = min(eligible, key=lambda n: (-records[n]["mean"], plan["policies"].index(n))) if eligible else None
    require(chosen == result["selected_policy"] and result["development_gate_passed"] == bool(eligible), "Decision differs")
    require(not result["promotion_authorized"], "Unexpected promotion")
    report = {"status": "PASS_INDEPENDENT_DEVELOPMENT_DECISION_AUDIT", "checked_at_utc": datetime.now(timezone.utc).isoformat(),
              "plan_sha256": sha(HERE / "plan.json"), "result_sha256": sha(HERE / "development/summary.json"),
              "source_pins_unchanged": True, "baseline_all267_fields_exact": True,
              "reconstructed_selected_policy": chosen, "all_policy_metrics_recomputed": True, "records": records,
              "scope": "Independent aggregation/selection from all rows; original unchanged official scorer was executed by frozen runner. This audit is not another retrieval or model run."}
    out = HERE / "independent-decision-audit.json"
    with out.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": report["status"], "sha256": sha(out), "selected": chosen}))


if __name__ == "__main__":
    main()

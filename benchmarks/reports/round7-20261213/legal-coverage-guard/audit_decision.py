"""Independently aggregate metrics and check guard receipts without rescoring."""
from collections import Counter, defaultdict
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


def inside(item, spans):
    return any(left <= item["start"] and item["end"] <= right for left, right in spans)


def main():
    plan = json.loads((HERE / "plan.json").read_bytes())
    result = json.loads((HERE / "development/summary.json").read_bytes())
    require(result["plan_sha256"] == sha(HERE / "plan.json"), "Plan identity mismatch")
    require((HERE / "PLAN-SHA256").read_text().split()[0] == sha(HERE / "plan.json"), "Pre-run digest mismatch")
    for path, expected in {**plan["source_hashes"], **plan["evidence_hashes"]}.items():
        require(sha(ROOT / path) == expected, "Source or prior evidence changed: " + path)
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
        fails = [g for g, v in group_scores.items() if v < result["results"]["baseline"]["groups"][g]["score"] - 1e-12]
        item = {"rows_sha256": sha(path), "mean": score, "paired": paired,
                "regressed_groups": fails,
                "loss_rows": [{"id": r["id"], "group": r["group"], "before": b["score"], "after": r["score"], "delta": d}
                              for r, b, d in zip(actual, baseline, deltas) if d < -1e-12],
                "eligible": name != "baseline" and score > result["results"]["baseline"]["score"] + 1e-12 and not fails}
        if name != "baseline":
            receipt_path = HERE / "development" / name / "guard-decisions.jsonl.gz"
            receipts = load_rows(receipt_path)
            require([r["id"] for r in receipts] == [r["id"] for r in baseline], "Receipt population/order differs")
            reasons, kinds, missing = Counter(), Counter(), Counter()
            adopted, changed, final_missing = 0, 0, 0
            for receipt, row, base in zip(receipts, actual, baseline, strict=True):
                require(receipt["route"] == row["route"], "Receipt route differs")
                require(receipt["baseline_spans"] == base["spans"], "Receipt baseline differs")
                anchors = receipt["query_anchor_occurrences"]
                omitted = [a for a in anchors if not inside(a, receipt["adaptive_spans"])]
                require(all(a["retained"] == inside(a, receipt["adaptive_spans"]) for a in anchors), "Retained flags differ")
                require(len(anchors) == receipt["baseline_query_anchor_count"] and len(omitted) == receipt["omitted_anchor_count"], "Anchor counts differ")
                adopt = bool(anchors) and not omitted
                reason = ("fallback_no_route" if row["route"] is None else
                          "fallback_no_baseline_query_anchors" if not anchors else
                          "fallback_missing_baseline_query_anchors" if omitted else
                          "adopt_all_baseline_query_anchors_preserved")
                require(adopt == receipt["adopted_adaptive"] and reason == receipt["reason"], "Guard predicate/reason differs")
                require(row["spans"] == (receipt["adaptive_spans"] if adopt else base["spans"]), "Output differs from selected full allocation")
                is_changed = row["spans"] != base["spans"]
                require(is_changed == receipt["output_changed_from_v2"], "Changed-output flag differs")
                source_kinds, omitted_kinds = Counter(a["kind"] for a in anchors), Counter(a["kind"] for a in omitted)
                require(dict(source_kinds) == receipt["baseline_anchor_counts_by_kind"] and dict(omitted_kinds) == receipt["omitted_anchor_counts_by_kind"], "Per-kind counts differ")
                final_missing += sum(not inside(a, row["spans"]) for a in anchors)
                reasons[reason] += 1
                kinds.update(source_kinds)
                missing.update(omitted_kinds)
                adopted += adopt
                changed += is_changed
            require(final_missing == 0, "Final output omitted a protected anchor")
            stats = {"decisions": len(receipts), "adopted": adopted, "fallbacks": len(receipts) - adopted,
                     "changed_from_v2": changed, "reasons": dict(reasons),
                     "baseline_anchor_counts_by_kind": dict(kinds),
                     "adaptive_omitted_anchor_counts_by_kind": dict(missing),
                     "final_output_omitted_baseline_anchor_count": final_missing}
            require(stats == result["guard"][name], "Aggregate guard statistics differ")
            item["guard"] = stats
            item["guard_receipts_sha256"] = sha(receipt_path)
        records[name] = item
    eligible = [n for n in plan["policies"] if records[n]["eligible"]]
    chosen = min(eligible, key=lambda n: (-records[n]["mean"], plan["policies"].index(n))) if eligible else None
    require(chosen == result["selected_policy"] and result["development_gate_passed"] == bool(eligible), "Decision differs")
    require(not result["promotion_authorized"] and result["previous_allocation_failures_remain_rejected"], "Unexpected promotion or retrospective relabel")
    report = {"status": "PASS_INDEPENDENT_DEVELOPMENT_DECISION_AND_GUARD_RECEIPT_AUDIT",
              "checked_at_utc": datetime.now(timezone.utc).isoformat(),
              "plan_sha256": sha(HERE / "plan.json"), "result_sha256": sha(HERE / "development/summary.json"),
              "source_and_evidence_pins_unchanged": True, "baseline_all267_fields_exact": True,
              "reconstructed_selected_policy": chosen, "records": records,
              "scope": "Independent aggregation and interval predicate checks from all saved rows/receipts. No retrieval, scorer or model rerun; not independent generalization evidence."}
    out = HERE / "independent-decision-audit.json"
    with out.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": report["status"], "sha256": sha(out), "selected": chosen}))


if __name__ == "__main__":
    main()

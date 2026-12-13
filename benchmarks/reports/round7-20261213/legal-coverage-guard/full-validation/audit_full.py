"""Independent saved-row audit of the frozen full historical regression."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import statistics
import argparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
DEV = HERE.parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    return [json.loads(line) for line in gzip.decompress(path.read_bytes()).splitlines()]


def metrics(values):
    groups = defaultdict(list)
    for row in values:
        groups[row["group"]].append(row["score"])
    return {"questions": len(values), "score": statistics.mean(r["score"] for r in values),
            "groups": {g: {"questions": len(v), "score": statistics.mean(v)} for g, v in groups.items()},
            "positive_overlap": sum(r["correct"] for r in values),
            "complete_coverage": sum(r["score"] == 1 for r in values),
            "max_tokens": max(r["tokens"] for r in values)}


def contained(anchor, spans):
    return any(left <= anchor["start"] and anchor["end"] <= right for left, right in spans)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads((HERE / "plan.json").read_bytes())
    result = json.loads((args.results / "summary.json").read_bytes())
    digest = sha(HERE / "plan.json")
    require(result["plan_sha256"] == digest and (HERE / "PLAN-SHA256").read_text().split()[0] == digest, "Plan digest differs")
    require(plan["policies"] == ["guard-frontload-150"] and result["policy"] == plan["policies"][0], "Unexpected candidate")
    for path, expected in {**plan["source_hashes"], **plan["evidence_hashes"]}.items():
        require(sha(ROOT / path) == expected, "Frozen source or evidence changed: " + path)
    runtime = json.loads((HERE / "runtime-expected.json").read_bytes())
    require(json.loads((args.results / "runtime-before.json").read_bytes()) == runtime
            == json.loads((args.results / "runtime-after.json").read_bytes()), "Runtime receipts differ")
    for path, identity in runtime["runtime_files"].items():
        require(sha(Path(path)) == identity["sha256"], "Runtime file changed after replay: " + path)
    upstream = Path(plan["upstream_source_root"])
    for path, expected in {**plan["upstream_source_hashes"], **plan["upstream_setup_modified_sha256"]}.items():
        require(sha(upstream / path) == expected, "Pinned upstream file changed: " + path)
    cache = Path(plan["data_cache_root"])
    for path, expected in plan["benchmark_data_hashes"].items():
        require(sha(cache / path) == expected, "Pinned benchmark file changed: " + path)
    historical = rows(ROOT / plan["historical_full_rows"])
    baseline = rows(args.results / "baseline/queries.jsonl.gz")
    actual = rows(args.results / result["policy"] / "queries.jsonl.gz")
    decisions = rows(args.results / result["policy"] / "guard-decisions.jsonl.gz")
    require(len(baseline) == len(actual) == len(decisions) == 776 and baseline == historical, "Full historical baseline parity differs")
    require(Counter(r["group"] for r in baseline) == {g: 194 for g in plan["historical_full_groups"]}, "Group population differs")
    require([r["id"] for r in actual] == [r["id"] for r in decisions] == [r["id"] for r in baseline], "Candidate/receipt population differs")
    dev_ids = set(json.loads((ROOT / plan["split_path"]).read_bytes())["dev_query_ids"])
    require([r for r in actual if r["id"] in dev_ids] == rows(DEV / "development" / result["policy"] / "queries.jsonl.gz"), "Selected development rows differ")
    require([r for r in baseline if r["id"] in dev_ids] == rows(DEV / "development/baseline/queries.jsonl.gz"), "Development baseline rows differ")
    partitions = {}
    for name, predicate in (("all776", lambda r: True), ("development267", lambda r: r["id"] in dev_ids),
                            ("historical509", lambda r: r["id"] not in dev_ids)):
        b = [r for r in baseline if predicate(r)]
        a = [r for r in actual if predicate(r)]
        deltas = [x["score"] - y["score"] for x, y in zip(a, b, strict=True)]
        paired = {"wins": sum(d > 1e-12 for d in deltas), "losses": sum(d < -1e-12 for d in deltas),
                  "ties": sum(abs(d) <= 1e-12 for d in deltas), "mean_delta": statistics.mean(deltas)}
        partitions[name] = {"baseline": metrics(b), "historical_v2": metrics(b), "candidate": metrics(a), "paired_vs_v2": paired}
    require(partitions == result["partitions"], "Independent aggregate metrics differ")
    allrows, check = partitions["all776"], partitions["historical509"]
    gates = {}
    for identity, reference in (("fresh", "baseline"), ("historical", "historical_v2")):
        gates["full_strictly_above_" + identity + "_v2"] = allrows["candidate"]["score"] > allrows[reference]["score"] + 1e-12
        gates["all_four_groups_nonregressing_vs_" + identity] = all(v["score"] >= allrows[reference]["groups"][g]["score"] - 1e-12 for g, v in allrows["candidate"]["groups"].items())
        gates["historical509_nonregressing_vs_" + identity] = check["candidate"]["score"] >= check[reference]["score"] - 1e-12
    require(gates == result["gates"] and all(gates.values()) == result["historical_regression_gate_passed"], "Gate decision differs")
    reasons, kinds, missing = Counter(), Counter(), Counter()
    adopted = changed = final_missing = 0
    for receipt, row, base in zip(decisions, actual, baseline, strict=True):
        require(row["route"] == base["route"] == receipt["route"] and row["group"] == base["group"], "Candidate route/group differs")
        require(receipt["baseline_spans"] == base["spans"], "Guard baseline receipt differs")
        anchors = receipt["query_anchor_occurrences"]
        omitted = [a for a in anchors if not contained(a, receipt["adaptive_spans"])]
        adopt = bool(anchors) and not omitted
        reason = ("fallback_no_route" if row["route"] is None else "fallback_no_baseline_query_anchors" if not anchors else
                  "fallback_missing_baseline_query_anchors" if omitted else "adopt_all_baseline_query_anchors_preserved")
        require(adopt == receipt["adopted_adaptive"] and reason == receipt["reason"], "Adoption predicate differs")
        require(all(a["retained"] == contained(a, receipt["adaptive_spans"]) for a in anchors), "Anchor retention flags differ")
        require(row["spans"] == (receipt["adaptive_spans"] if adopt else base["spans"]), "Output is not chosen complete allocation")
        require(len(anchors) == receipt["baseline_query_anchor_count"] and len(omitted) == receipt["omitted_anchor_count"], "Anchor count differs")
        counts, omitted_counts = Counter(a["kind"] for a in anchors), Counter(a["kind"] for a in omitted)
        require(dict(counts) == receipt["baseline_anchor_counts_by_kind"] and dict(omitted_counts) == receipt["omitted_anchor_counts_by_kind"], "Anchor-kind counts differ")
        is_changed = row["spans"] != base["spans"]
        require(is_changed == receipt["output_changed_from_v2"], "Changed-output flag differs")
        require(len(row["spans"]) <= 5 and row["tokens"] <= 4096, "Recorded caller budget failure")
        ordered = sorted(row["spans"])
        require(all(b <= c for (_, b), (c, _) in zip(ordered, ordered[1:])), "Recorded overlap")
        final_missing += sum(not contained(a, row["spans"]) for a in anchors)
        adopted += adopt
        changed += is_changed
        reasons[reason] += 1
        kinds.update(counts)
        missing.update(omitted_counts)
    guard = {"decisions": 776, "adopted": adopted, "fallbacks": 776 - adopted, "changed_from_v2": changed,
             "reasons": dict(reasons), "baseline_anchor_counts_by_kind": dict(kinds),
             "adaptive_omitted_anchor_counts_by_kind": dict(missing), "final_output_omitted_baseline_anchor_count": final_missing}
    require(final_missing == 0 and guard == result["guard"], "Guard receipt aggregate differs")
    losses = [{"id": a["id"], "group": a["group"], "partition": "development267" if a["id"] in dev_ids else "historical509",
               "delta": a["score"] - b["score"], "baseline": b, "candidate": a}
              for a, b in zip(actual, baseline) if a["score"] < b["score"] - 1e-12]
    require(losses == json.loads((args.results / result["policy"] / "losses.json").read_bytes()), "Full loss list differs")
    require(len(losses) == result["individual_loss_count"], "Loss count differs")
    require(not result["promotion_authorized"] and not result["official_cli_and_native_store_validated"], "Source replay cannot claim external promotion or store/CLI completion")
    report = {"checked_at_utc": datetime.now(timezone.utc).isoformat(), "status": "PASS_INDEPENDENT_FULL_ROW_GATE_AND_GUARD_RECEIPT_AUDIT",
              "plan_sha256": digest, "summary_sha256": sha(args.results / "summary.json"), "all776_baseline_fields_exact": True,
              "development267_fields_exact": True, "gates": gates, "guard": guard, "loss_count": len(losses),
              "historical_regression_gate_passed": all(gates.values()),
              "scope": "Independent aggregation/interval audit of complete saved rows, without retrieval/scorer/model rerun; all data historically exposed."}
    with (args.results / "independent-audit.json").open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

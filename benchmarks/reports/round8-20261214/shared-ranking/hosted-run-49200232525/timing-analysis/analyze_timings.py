"""Read-only standard-library audit of the complete hosted synthetic timings.

This does not import the retriever, tokenize sources, or execute a benchmark.
It writes only derived summaries outside the input evidence directory.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import statistics

QUESTIONS = (
    "What records can an auditor inspect?",
    "Define Register and 12.5% inspection adjustment",
)
MODES = ("cold-normalizer", "warm-normalizer")
SIZES = (16, 128, 512)
PLAN_SHA256 = "c04b426a5ec9acef22e78c8f2fd36393ee80b7640f1f334aceff8e3f3b31b835"
RESULT_SHA256 = "cf1c4c7174d821056a403bef50241d617b8084c1b08a4f64758e0db4b531a6b4"
FROZEN_MODULES = {
    "frozen_guard": "11f6121f490034918349e27f2ae679b5ef5d3dbab0d946a7c7aacb430cfba54b",
    "shared_guard": "155b6fcde24cc764c5466b3d4a4e9910666cfb522c445c819a5ce259c827e69b",
    "v2": "8773283ef97feee25842b5ea3b7897a2ea866ebb1cfbdd717d728300d4092efb",
    "sections": "035bf2b0184c9ecc9d599a85ddda7e2c709264cd58add1650911a3cfb06ac4e4",
}
SYNTHETIC_INPUTS = {
    16: (6798, "2a82a32aabf6678f5f2f4af08b4f12b3225d1818564188dc5e4f1556ee8c12be"),
    128: (54354, "6c3a991b003d951e4515757364b8858a97c37490f4c5845b47e2632b0597acf4"),
    512: (217990, "4cbb9a7accb14a67eda295a1956a1904a70841e9ce654179041f8efa45ea63ad"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def numeric(value, description):
    require(type(value) in (int, float) and math.isfinite(value) and value > 0,
            f"Nonpositive or nonfinite {description}")
    return value


def describe(values):
    ordered = sorted(values)
    return {"samples": len(values), "p50_ms": statistics.median(values),
            "p95_ms": ordered[math.ceil(.95 * len(values)) - 1],
            "min_ms": ordered[0], "max_ms": ordered[-1]}


def identity(group):
    return group["sections"], group["question"], group["mode"]


def label(group):
    return f"{group['sections']} / Q{QUESTIONS.index(group['question']) + 1} / {group['mode']}"


def fixture_identity(section_count):
    """Rebuild authored fixture text only; no tokenizer or retrieval is run."""
    headings = ("Archive Retention", "Inspection Rights", "Equipment Rotation", "Ordinary Operations")
    paragraphs = ["Juniper Observatory operations charter.\n"]
    for index in range(section_count):
        paragraphs.append(
            f"Section {index % 90 + 1}.1 {headings[index % 4]}.\n"
            f'The "Register {index}" means the original dated ledger for station {index}. '
            "During ordinary operations the custodian retains signed observations for twelve moons. "
            "An independent auditor may inspect those records and copy the original inspection notes. "
            "A keeper rotates instruments after routine calibration and records the change. "
            f"The permitted inspection adjustment is {index % 17 + 1}.5% of its initial quantity.\n"
        )
    text = "\n".join(paragraphs)
    return len(text), hashlib.sha256(text.encode("utf8")).hexdigest()


def audit(evidence):
    manifest = json.loads((evidence / "artifact-manifest.json").read_bytes())["files"]
    audited_inputs = {}

    def load(relative):
        path = evidence / relative
        data = path.read_bytes()
        actual = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
        require(actual == manifest[relative], f"Artifact manifest mismatch: {relative}")
        audited_inputs[relative] = actual
        return json.loads(data)

    result = load("synthetic-attempt2/results.json")
    plan = load("synthetic-plan.json")
    receipt = load("synthetic-receipt.json")
    checkpoint = load("synthetic-checkpoint.json")
    before = load("synthetic-identity-before.json")
    after = load("synthetic-identity-after.json")
    activation = load("hosted-execution.json")
    authorization = load("authorization-verification.json")
    prior = load("synthetic-attempt1/receipt.json")
    require(audited_inputs["synthetic-attempt2/results.json"]["sha256"] == RESULT_SHA256,
            "Unexpected exact result file")
    require(audited_inputs["synthetic-plan.json"]["sha256"] == PLAN_SHA256,
            "Frozen synthetic plan differs")
    require(receipt["result_sha256"] == RESULT_SHA256 and receipt["exit_code"] == 0
            and receipt["status"] == "COMPLETE_AWAITING_ARTIFACT_UPLOAD"
            and checkpoint["state"] == "COMPLETE", "Incomplete hosted execution")
    require(receipt["groups"] == 12 and receipt["timed_calls"] == 432,
            "Receipt counts differ")
    require(activation["synthetic_plan_sha256"] == PLAN_SHA256
            and activation["maximum_synthetic_attempt2_runs"] == 1
            and activation["execution_authorized"] is True, "Recovery activation differs")
    require(authorization["head"] == "0291ddbd022fb0b4819f845d4f27449b11a1db28"
            and authorization["run_id"] == "49200232525"
            and authorization["run_attempt"] == 1
            and authorization["prior_failure_preserved"] is True, "Unexpected hosted identity")
    require(activation["prior_attempt_receipt_sha256"]
            == audited_inputs["synthetic-attempt1/receipt.json"]["sha256"],
            "Original failed attempt receipt changed")
    require(prior["status"] == "failed" and prior["exit_code"] == 120,
            "Original failed attempt missing")
    for relative in ("synthetic-attempt1/results.json", "synthetic-attempt1/benchmark.log"):
        path = evidence / relative
        actual = {"sha256": sha256(path), "bytes": path.stat().st_size}
        require(actual == manifest[relative] and actual["bytes"] == 0,
                f"Original empty output changed: {relative}")
        audited_inputs[relative] = actual
    require(before == after, "Runtime or source identities changed during timing")
    require(result["schema"] == "amb-shared-ranking-synthetic-v1", "Unexpected timing schema")
    require(result["rounds"] == plan["rounds"] == 6
            and result["repetitions_per_round_per_arm"]
            == plan["repetitions_per_round_per_arm"] == 3,
            "Unexpected repetitions or rounds")
    require(plan["groups"] == 12 and plan["timed_calls"] == 432
            and plan["sections"] == list(SIZES) and plan["modes"] == list(MODES),
            "Unexpected frozen grid")
    require(result["environment"]["text_backend"] == "native"
            and result["environment"]["tiktoken"] == "0.12.0",
            "Unexpected active backend or tokenizer")
    runtime = before["runtime"]
    require(runtime["memory_book_backend"] == "native"
            and runtime["tiktoken_version"] == "0.12.0", "Runtime receipt mismatch")
    native = result["environment"]["native_extension"]
    require(runtime["runtime_files"][native["path"]]["sha256"] == native["sha256"],
            "Native binary hash mismatch")
    for name, expected in FROZEN_MODULES.items():
        require(result["source_files"][name]["sha256"] == expected,
                f"Frozen source identity differs: {name}")

    expected_groups = [(size, question, mode) for size in SIZES
                       for question in QUESTIONS for mode in MODES]
    groups, calls = result["groups"], result["raw_calls"]
    require(len(groups) == 12 and [identity(g) for g in groups] == expected_groups,
            "Group identity/order/count mismatch")
    require(len(calls) == 432, "Incomplete timed-call list")
    expected_calls = []
    for size, question, mode in expected_groups:
        for round_number in range(6):
            order = ["frozen", "shared"] if round_number % 2 == 0 else ["shared", "frozen"]
            for repetition in range(3):
                for implementation in order:
                    expected_calls.append((size, question, mode, round_number,
                                           repetition, implementation, order))
    seen = set()
    by_group = defaultdict(list)
    for position, (call, expected) in enumerate(zip(calls, expected_calls, strict=True)):
        key = (*identity(call), call["round"], call["repetition"], call["implementation"])
        require(type(call["sections"]) is int and type(call["round"]) is int
                and type(call["repetition"]) is int, "Integer identity type mismatch")
        require((*key, call["order"]) == expected, f"Call order/identity differs at {position}")
        require(key not in seen, f"Duplicate timed call: {key}")
        seen.add(key)
        numeric(call["ms"], f"timing at {position}")
        by_group[identity(call)].append(call)

    records, index_builds, receipts_by_query = [], {}, {}
    for group in groups:
        size, question, mode = identity(group)
        rows = by_group[identity(group)]
        require(group["k"] == 5 and group["budget_tokens"] == (384 if size == 16 else 4096),
                "Source/result-count budget differs")
        require((group["source_characters"], group["source_sha256"])
                == SYNTHETIC_INPUTS[size] == fixture_identity(size),
                "Synthetic original-source identity differs")
        require(type(group["source_tokens"]) is int and group["source_tokens"] > 0
                and group["source_blocks"] == math.ceil(group["source_tokens"] / 80),
                "Source-index dimensions are inconsistent")
        require(group["exact_receipts"] is True
                and re.fullmatch("[0-9a-f]{64}", group["complete_receipt_sha256"]) is not None,
                "Incomplete exact-receipt marker")
        query_key = (size, question)
        if query_key in receipts_by_query:
            require(receipts_by_query[query_key] == group["complete_receipt_sha256"],
                    "Cold/warm full receipt digests differ")
        receipts_by_query[query_key] = group["complete_receipt_sha256"]
        numeric(group["source_index_build_ms"], "source index construction time")
        index_record = {k: group[k] for k in ("source_characters", "source_sha256",
                                              "source_tokens", "source_blocks",
                                              "source_index_build_ms")}
        if size in index_builds:
            require(index_record == index_builds[size], "Repeated source-index metadata differs")
        index_builds[size] = index_record
        summaries = {}
        for implementation in ("frozen", "shared"):
            values = [row["ms"] for row in rows if row["implementation"] == implementation]
            require(len(values) == 18, "Incomplete arm samples")
            summaries[implementation] = describe(values)
            require(summaries[implementation] == group["timings"][implementation],
                    f"Reported timing summary differs: {label(group)} / {implementation}")
        ratios = {metric: summaries["shared"][metric + "_ms"] / summaries["frozen"][metric + "_ms"]
                  for metric in ("p50", "p95")}
        for metric, ratio in ratios.items():
            require(ratio == group["shared_to_frozen_" + metric + "_ratio"],
                    f"Reported {metric} ratio differs")
        paired_rounds = []
        for round_number in range(6):
            round_rows = [row for row in rows if row["round"] == round_number]
            medians = {}
            for implementation in ("frozen", "shared"):
                arm = [row for row in round_rows if row["implementation"] == implementation]
                require([row["repetition"] for row in arm] == [0, 1, 2],
                        "Incomplete within-round pairing")
                medians[implementation] = statistics.median(row["ms"] for row in arm)
            paired_rounds.append({"round": round_number, "frozen_median_ms": medians["frozen"],
                                  "shared_median_ms": medians["shared"],
                                  "ratio": medians["shared"] / medians["frozen"]})
        paired_ratios = [row["ratio"] for row in paired_rounds]
        records.append({
            "label": label(group), "sections": size, "question": question, "mode": mode,
            "timings": summaries, "p50_ratio": ratios["p50"], "p95_ratio": ratios["p95"],
            "p50_reduction_percent": 100 * (1 - ratios["p50"]),
            "paired_rounds": paired_rounds,
            "paired_round_ratio_min": min(paired_ratios),
            "paired_round_ratio_median": statistics.median(paired_ratios),
            "paired_round_ratio_max": max(paired_ratios),
            "paired_rounds_shared_faster": sum(value < 1 for value in paired_ratios),
            "paired_rounds_shared_slower": sum(value > 1 for value in paired_ratios),
            "paired_rounds_tied": sum(value == 1 for value in paired_ratios),
            "complete_receipt_sha256": group["complete_receipt_sha256"],
        })

    worst_p95 = max(records, key=lambda item: item["p95_ratio"])
    worst_rows = by_group[identity(worst_p95)]
    worst_shared_call = max((row for row in worst_rows if row["implementation"] == "shared"),
                            key=lambda item: item["ms"])
    all_rounds = [round_row["ratio"] for group in records for round_row in group["paired_rounds"]]
    summary = {
        "groups": 12, "timed_calls": 432, "matched_call_pairs": 216, "group_round_pairs": 72,
        "p50_shared_faster_groups": sum(group["p50_ratio"] < 1 for group in records),
        "p50_shared_slower_groups": sum(group["p50_ratio"] > 1 for group in records),
        "p95_shared_faster_groups": sum(group["p95_ratio"] < 1 for group in records),
        "p95_shared_slower_groups": sum(group["p95_ratio"] > 1 for group in records),
        "paired_rounds_shared_faster": sum(ratio < 1 for ratio in all_rounds),
        "paired_rounds_shared_slower": sum(ratio > 1 for ratio in all_rounds),
        "paired_rounds_tied": sum(ratio == 1 for ratio in all_rounds),
        "p50_reduction_percent_min": min(group["p50_reduction_percent"] for group in records),
        "p50_reduction_percent_max": max(group["p50_reduction_percent"] for group in records),
        "equal_weight_group_p50_ratio_geometric_mean":
            math.exp(statistics.mean(math.log(group["p50_ratio"]) for group in records)),
        "geometric_mean_limit": "Each of the 12 synthetic groups has equal weight; not a traffic-weighted or end-to-end speedup.",
        "worst_p50_group": max(records, key=lambda item: item["p50_ratio"])["label"],
        "worst_p95_group": worst_p95["label"],
        "worst_p95_ratio": worst_p95["p95_ratio"],
        "worst_p95_shared_call": worst_shared_call,
        "slow_p95_groups": [group["label"] for group in records if group["p95_ratio"] > 1],
    }
    return {
        "schema": "amb-shared-ranking-timing-analysis-v1", "status": "PASS",
        "audited_inputs": audited_inputs,
        "provenance": {"run_id": authorization["run_id"], "run_attempt": authorization["run_attempt"],
                       "source_commit": authorization["head"], "results_sha256": RESULT_SHA256,
                       "synthetic_plan_sha256": PLAN_SHA256},
        "validated": ["manifest hashes and sizes for all timing/provenance inputs",
                      "complete successful hosted receipt and checkpoint",
                      "unchanged before/after source and native runtime identities",
                      "original failed attempt retained with its empty outputs",
                      "12 exact ordered source/query/cache groups",
                      "432 unique calls in the frozen alternating AB/BA order",
                      "216 exact repetition pairs; 72 complete three-repetition round pairs",
                      "all reported arm summaries and p50/p95 ratios recomputed from raw calls",
                      "source identities, budgets, index dimensions and cross-mode receipt digests"],
        "exact_output_gate": {
            "runner_checks": "Frozen runner compares the complete spans/guard receipt after every timed call before saving a completed result.",
            "independent_analysis_scope": "This audit independently recomputes timing and record integrity; raw_calls contain durations, not each full span/guard body.",
            "independent_spans_recomputed": False,
            "public_full776_scope": "Separate historical source replay and independent audit; no official CLI, native-store throughput or accepted leaderboard rank is inferred.",
        },
        "environment": result["environment"],
        "initialization": {"tokenizer_initialization_ms": result["tokenizer_initialization_ms"],
                           "unique_source_index_builds": index_builds,
                           "hosted_process_seconds_including_identity_checks":
                               receipt["process_seconds_including_identity_checks"]},
        "boundaries": {"timed": result["timed_boundary"], "excluded": result["excluded"],
                       "cache_protocol": result["cache_protocol"],
                       "p95": "Nearest-rank p95 of 18 samples per arm equals that arm's maximum; no precise tail-distribution or confidence claim.",
                       "host": "One hosted machine and synthetic workload; host scheduling was not experimentally controlled.",
                       "failed_attempt": "The failed local attempt has no timing samples and is not compared to hosted wall time."},
        "summary": summary, "groups": records,
    }


def markdown(report):
    summary, environment = report["summary"], report["environment"]
    lines = [
        "# Hosted shared-ranking synthetic timings",
        "",
        "The independent raw-record audit passes for all **12 groups, 432 calls, "
        "216 repetition pairs and 72 group-round pairs**. Every published p50/p95 "
        "and ratio matches a fresh calculation from the original timings.",
        "",
        f"Shared ranking has lower pooled p50 in **{summary['p50_shared_faster_groups']}/12 groups**, "
        f"with reductions from **{summary['p50_reduction_percent_min']:.4f}% to "
        f"{summary['p50_reduction_percent_max']:.4f}%**. Pooled p95 is lower in "
        f"**{summary['p95_shared_faster_groups']}/12** and higher in "
        f"**{summary['p95_shared_slower_groups']}/12**. All slower results remain below.",
        "",
        f"The six-round comparisons contain **{summary['paired_rounds_shared_faster']}/72** lower "
        f"shared round medians and **{summary['paired_rounds_shared_slower']}/72** higher ones. "
        "These are repeated synthetic group-round measurements, not independent tasks.",
        "",
        "## Complete pooled measurements",
        "",
        "Q1: What records can an auditor inspect?  ",
        "Q2: Define Register and 12.5% inspection adjustment",
        "",
        "Ratios are shared / frozen; values above one are slower. Times are milliseconds.",
        "",
        "| Group | Frozen p50 | Shared p50 | p50 ratio | Frozen p95 | Shared p95 | p95 ratio |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for group in report["groups"]:
        frozen, shared = group["timings"]["frozen"], group["timings"]["shared"]
        lines.append(f"| {group['label']} | {frozen['p50_ms']:.6f} | {shared['p50_ms']:.6f} | "
                     f"{group['p50_ratio']:.6f} | {frozen['p95_ms']:.6f} | "
                     f"{shared['p95_ms']:.6f} | {group['p95_ratio']:.6f} |")
    lines += [
        "",
        "**Each arm has 18 samples in each group. Nearest-rank p95 is therefore the "
        "maximum observed value.** It is not a high-precision estimate of a production "
        "tail distribution.",
        "",
        "## All six paired round ratios",
        "",
        "Each entry is median(shared three repetitions) / median(frozen three repetitions) "
        "within that round. R1–R6 correspond to stored round IDs 0–5. The first arm "
        "alternates between frozen and shared; every round retains all three repetition pairs.",
        "",
        "| Group | R1 | R2 | R3 | R4 | R5 | R6 | Min–max | Slower rounds |",
        "|---|---:|---:|---:|---:|---:|---:|---|---:|",
    ]
    for group in report["groups"]:
        values = " | ".join(f"{row['ratio']:.6f}" for row in group["paired_rounds"])
        lines.append(f"| {group['label']} | {values} | {group['paired_round_ratio_min']:.6f}–"
                     f"{group['paired_round_ratio_max']:.6f} | {group['paired_rounds_shared_slower']} |")
    lines += [
        "",
        "## Every arm's minimum and maximum",
        "",
        "| Group | Frozen min–max ms | Shared min–max ms |",
        "|---|---:|---:|",
    ]
    for group in report["groups"]:
        frozen, shared = group["timings"]["frozen"], group["timings"]["shared"]
        lines.append(f"| {group['label']} | {frozen['min_ms']:.6f}–{frozen['max_ms']:.6f} | "
                     f"{shared['min_ms']:.6f}–{shared['max_ms']:.6f} |")
    worst = next(group for group in report["groups"] if group["label"] == summary["worst_p95_group"])
    raw = summary["worst_p95_shared_call"]
    lines += [
        "",
        "## Slow groups and limits",
        "",
        f"The worst p95 ratio is **{summary['worst_p95_group']}**, at "
        f"**{summary['worst_p95_ratio']:.6f}×**: frozen "
        f"{worst['timings']['frozen']['p95_ms']:.6f} ms, shared "
        f"{worst['timings']['shared']['p95_ms']:.6f} ms. Its largest shared call is "
        f"stored round {raw['round']}, repetition {raw['repetition']}. The measurement "
        "does not diagnose the cause; the observation is retained without removal.",
        "",
        "All p95 regressions: " + "; ".join(summary["slow_p95_groups"]) + ".",
        "",
        f"The descriptive, equally weighted geometric mean of the twelve p50 ratios is "
        f"{summary['equal_weight_group_p50_ratio_geometric_mean']:.9f}. It does not "
        "represent a traffic-weighted system or end-to-end acceleration.",
        "",
        "The timed boundary begins with a prepared source index and ends after both "
        "allocations and the complete occurrence guard. Cold means the Porter "
        "normalization dictionary was cleared; it does not mean cold SQLite, disk, "
        "operating-system or model caches. Warm restores the same saved dictionary "
        "before both arms. No result cache is used.",
        "",
        "Source ingestion, routing, persisted-source reads, official CLI execution, "
        "LLM inference and end-to-end task time are outside these timings. This is "
        "one hosted machine with three authored sources and two queries, not a "
        "production workload, new quality score or accepted leaderboard place.",
        "",
        "## Exact-output evidence and recovery",
        "",
        "The frozen runner checks complete span/guard equality after every timed call "
        "and only then writes a complete result. The timing artifact records group "
        "receipt digests and durations, not a separate full span body for every call. "
        "This audit independently checks record integrity and recomputes all timing "
        "statistics; it does not claim to have independently regenerated the spans. "
        "The complete 776-question source replay is a separate artifact and audit.",
        "",
        "The failed local attempt remains preserved with exit 120 and empty timing "
        "outputs. It supplies no performance sample. Its 833.869-second process "
        "duration is not a comparison baseline for this hosted recovery; no best-of "
        "selection or parameter change was made.",
        "",
        "## Environment and initialization",
        "",
        f"- CPU: {environment['cpu_model']}; {environment['logical_cpus']} logical CPUs.",
        f"- Python: {environment['python']}.",
        f"- SQLite: {environment['sqlite']}; tiktoken: {environment['tiktoken']}.",
        f"- MemoryBook: {environment['memory_book_version']}; identified backend: {environment['text_backend']}.",
        f"- Native binary SHA256: {environment['native_extension']['sha256']}.",
        f"- Tokenizer initialization: {report['initialization']['tokenizer_initialization_ms']:.6f} ms.",
        f"- Complete hosted synthetic process including identity checks: "
        f"{report['initialization']['hosted_process_seconds_including_identity_checks']:.6f} seconds.",
        "",
        "| Source sections | Characters | Tokens | Index blocks | Index construction ms |",
        "|---:|---:|---:|---:|---:|",
    ]
    for size, entry in report["initialization"]["unique_source_index_builds"].items():
        lines.append(f"| {size} | {entry['source_characters']} | {entry['source_tokens']} | "
                     f"{entry['source_blocks']} | {entry['source_index_build_ms']:.6f} |")
    lines += [
        "",
        "Index construction was measured once for each source and reused across its "
        "query/cache groups. Those costs are not multiplied by the number of table rows.",
        "",
        "## Reproduce this read-only analysis",
        "",
        "From this directory run:",
        "",
        chr(96) * 3 + "bash",
        "python analyze_timings.py --evidence ../evidence --output .",
        chr(96) * 3,
        "",
        "Only Python's standard library is needed. The script does not import or run "
        "the retriever, and it refuses to write inside the evidence directory. "
        "Existing identical reports may be rechecked; differing reports are not overwritten.",
        "",
        "[Original raw results](../evidence/synthetic-attempt2/results.json) · "
        "[Hosted receipt](../evidence/synthetic-receipt.json) · "
        "[Complete derived metrics](metrics-analysis.json) · "
        "[Read-only analyzer](analyze_timings.py).",
        "",
        f"Source commit: {report['provenance']['source_commit']}.  ",
        f"GitHub Actions run: {report['provenance']['run_id']}, attempt "
        f"{report['provenance']['run_attempt']}.  ",
        f"Original results SHA256: {report['provenance']['results_sha256']}.",
        "",
    ]
    return "\n".join(lines)


def write_identical_or_new(path, content):
    encoded = content.encode("utf8")
    if path.exists():
        require(path.read_bytes() == encoded, f"Refusing to overwrite differing analysis: {path}")
    else:
        path.write_bytes(encoded)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    evidence, output = args.evidence.resolve(), args.output.resolve()
    require(output != evidence and not output.is_relative_to(evidence),
            "Derived output must stay outside the original evidence directory")
    before = {str(path.relative_to(evidence)): sha256(path)
              for path in evidence.rglob("*") if path.is_file()}
    report = audit(evidence)
    report["analyzer_sha256"] = sha256(Path(__file__))
    output.mkdir(parents=True, exist_ok=True)
    write_identical_or_new(output / "metrics-analysis.json",
                          json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    write_identical_or_new(output / "RESULTS.md", markdown(report))
    after = {str(path.relative_to(evidence)): sha256(path)
             for path in evidence.rglob("*") if path.is_file()}
    require(before == after, "Original evidence changed during analysis")
    print(json.dumps({"status": report["status"], "evidence_unchanged": True,
                      "summary": report["summary"]}, indent=2))


if __name__ == "__main__":
    main()

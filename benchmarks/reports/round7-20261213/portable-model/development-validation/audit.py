#!/usr/bin/env python3
"""Independent, zero-inference audit of the frozen Round7 paired development run.

Only this directory receives writes. The source-only phase independently
reconstructs every ranking before evaluation-only data is opened. Runtime/model
files are hashed, never instantiated for inference. The unchanged official
metric module is executed separately and compared with independent arithmetic.
"""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
WORK = REPO.parent
PORTABLE = HERE.parent
OLD = REPO / "benchmarks/reports/round5-20261211/convomem-quality"
COMMIT = "2a1e4716435a14b17bce87f3c7d37483e80cd46c"
PLAN_SHA = "6ca573be12b63d3a15aad7871d7f01484151f921903667c0e6a1d01f9f54bda7"
NAMES = ("control", "u8u8", "fp32")
PRIMARY = ("hitRate", "evidenceRecall", "allEvidenceRecall")
TOL = 1e-12
checks = Counter()


def check(condition, label, group="data"):
    checks[group] += 1
    if not condition:
        raise AssertionError(label)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def call_bytes(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def info(path):
    return {"bytes": path.stat().st_size, "sha256": sha(path)}


def pin(path, expected, label):
    actual = info(path)
    check(actual["sha256"] == expected["sha256"], label + " SHA256", "provenance")
    if "bytes" in expected:
        check(actual["bytes"] == expected["bytes"], label + " bytes", "provenance")
    return actual


def eq_tree(actual, expected, path="root", tolerance=TOL):
    if isinstance(expected, dict):
        check(isinstance(actual, dict) and set(actual) == set(expected), path + " keys", "score")
        for key in expected:
            eq_tree(actual[key], expected[key], path + "." + key, tolerance)
    elif isinstance(expected, list):
        check(isinstance(actual, list) and len(actual) == len(expected), path + " length", "score")
        for i, (a, b) in enumerate(zip(actual, expected)):
            eq_tree(a, b, path + "[" + str(i) + "]", tolerance)
    elif isinstance(expected, (int, float)) and not isinstance(expected, bool):
        check(isinstance(actual, (int, float)) and math.isfinite(actual)
              and abs(actual - expected) <= tolerance, path + " value", "score")
    else:
        check(actual == expected, path + " exact", "score")


def git_blob_hashes(paths):
    proc = subprocess.Popen(["git", "-C", str(REPO), "cat-file", "--batch"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    requests = "".join(COMMIT + ":" + rel + "\n" for rel in paths).encode()
    output, _ = proc.communicate(requests)
    check(proc.returncode == 0, "published Git objects readable", "provenance")
    stream = io.BytesIO(output)
    answer = {}
    for rel in paths:
        header = stream.readline().decode().strip().split()
        check(len(header) == 3 and header[1] == "blob", "published blob " + rel, "provenance")
        size = int(header[2])
        blob = stream.read(size)
        check(stream.read(1) == b"\n", "Git blob framing", "provenance")
        answer[rel] = {"gitObject": header[0], "bytes": size, "sha256": digest(blob)}
    check(not stream.read(), "Git batch exhausts exact objects", "provenance")
    return answer


def deterministic_archive(run, scored, execution):
    entries, bodies = [], {}
    for directory in (run, scored, execution):
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                name = str(path.relative_to(WORK))
                raw = path.read_bytes()
                bodies[name] = raw
                entries.append({"path": name, "bytes": len(raw), "sha256": digest(raw)})
    entries.sort(key=lambda row: row["path"])
    target = HERE / "original-observation.zip"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for entry in entries:
            meta = zipfile.ZipInfo(entry["path"], (1980, 1, 1, 0, 0, 0))
            meta.create_system = 3
            meta.external_attr = 0o100644 << 16
            meta.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(meta, bodies[entry["path"]], compresslevel=9)
    content = buffer.getvalue()
    if not target.exists():
        target.write_bytes(content)
    check(target.read_bytes() == content, "archive reproducible byte-for-byte", "archive")
    with zipfile.ZipFile(target) as archive:
        check(archive.testzip() is None, "archive CRCs", "archive")
        check(archive.namelist() == [e["path"] for e in entries], "archive file inventory", "archive")
        for entry in entries:
            check(archive.read(entry["path"]) == bodies[entry["path"]],
                  "lossless archive " + entry["path"], "archive")
    index = {"format": "ZIP_DEFLATED level 9; sorted names; fixed 1980-01-01 timestamp; regular 0644",
             "files": entries, "fileCount": len(entries), "uncompressedBytes": sum(e["bytes"] for e in entries),
             "archive": {"path": target.name, **info(target)},
             "scope": "Exact bytes of original run, score outputs and process logs; no source/result replacement."}
    write_json(HERE / "archive-index.json", index)
    return index


def independently_rank(features, cap):
    """Algebraic fixed-policy reconstruction; imports no project/model code."""
    positions = [tuple(p) for p in features["positions"]]
    n, baseline = len(positions), features["baseline_count"]
    if not n or cap <= 0:
        return []
    own, context, lexical = (features[k] for k in ("own", "context", "lexical"))
    prefix_order = sorted(range(baseline), key=lambda i: (
        -(.25 * own[i] + .75 * context[i] + 12 * math.log(max(1e-9, lexical[i] / lexical[0]))),
        positions[i]))
    chosen = prefix_order[:min(5, cap)]
    tail = sorted(set(range(n)) - set(chosen),
                  key=lambda i: (-((1 - .25) * own[i] + .25 * context[i]), positions[i]))
    chosen += tail[:max(0, cap - len(chosen))]
    return [positions[i] for i in chosen]


def source_phase(plan, run, cache):
    # Evaluation-only file and scored reports are deliberately not opened here.
    sources = read(cache / "source-only.json")
    freeze = read(OLD / "development-freeze.json")
    indices = freeze["developmentIndices"]
    check(len(sources) == 525 and len(indices) == 105 and indices == sorted(set(indices)),
          "full source and fixed development population", "source")
    total_messages = 0
    for query in sources:
        check(set(query) == {"question", "sessions"} and type(query["question"]) is str,
              "source-only query shape", "source")
        for session in query["sessions"]:
            check(type(session) is list, "source-only sessions", "source")
            for message in session:
                check(set(message) == {"speaker", "text"} and
                      all(type(v) is str for v in message.values()), "source-only message shape", "source")
                total_messages += 1
    check(total_messages == 24696, "full source messages", "source")
    features = [json.loads(line) for line in gzip.decompress((run / "features.jsonl.gz").read_bytes()).splitlines()]
    rankings = read(run / "rankings.json")
    old_features = [json.loads(line) for line in gzip.decompress((OLD / "development/features.jsonl.gz").read_bytes()).splitlines()]
    check([f["index"] for f in features] == indices, "all fresh feature indices", "source")
    check([f["index"] for f in old_features] == indices, "all historical feature indices", "source")
    check(tuple(rankings["candidates"]) == NAMES, "fixed candidate order", "source")
    check(plan["selection"] == {"dense_candidates": 40, "context_mix": .25, "fusion_weight": 0,
                                "protected": 5, "neighbor_penalty": 0}, "fixed selection policy", "source")
    independently_rebuilt = {name: [] for name in (*NAMES, "historical")}
    observations = {"queries": 105, "messages": 0, "sharedPredictCalls": 0, "predictCallsPerExport": 0,
                    "onnxBatchesPerExport": 0, "logitsPerExport": 0, "candidatePositions": 0,
                    "queryBlockPatterns": Counter(), "historicalFeatureFieldExactQueries": Counter(),
                    "predictObservationMs": {name: [] for name in NAMES},
                    "indexLatencyMs": [], "sharedFeatureLatencyMs": []}
    for offset, (record, previous) in enumerate(zip(features, old_features)):
        index, query = indices[offset], sources[indices[offset]]
        count = sum(map(len, query["sessions"]))
        cap = min(10, max(0, count - 1))
        ordinals = [si for si, session in enumerate(query["sessions"]) if session]
        check(record["sourceMessages"] == record["indexedMessages"] == record["semanticSources"] == count,
              "source coverage " + str(index), "source")
        check(record["sourceAudit"] is True and record["effectiveCap"] == cap and
              record["originalOrdinals"] == ordinals, "original ordinals/cap " + str(index), "source")
        observations["messages"] += count
        common = record["features"]
        positions = [tuple(pos) for pos in common["positions"]]
        n, baseline = len(positions), common["baseline_count"]
        check(n <= min(80, count) and len(set(positions)) == n and
              type(baseline) is int and 0 <= baseline <= min(40, n), "candidate geometry", "source")
        for si, ti in positions:
            check(type(si) is int and type(ti) is int and 0 <= si < len(ordinals)
                  and 0 <= ti < len(query["sessions"][ordinals[si]]), "original candidate", "source")
        for field in ("lexical", "own", "context", "lexical_ranks", "dense_ranks"):
            check(len(common[field]) == n, "common feature lengths", "source")
        check(all(math.isfinite(v) for field in ("lexical", "own", "context") for v in common[field]),
              "finite common features", "source")
        check(all(v >= 0 for v in common["lexical"]) and (not baseline or common["lexical"][0] > 0),
              "valid lexical values", "source")
        for field in ("lexical_ranks", "dense_ranks"):
            check(all(v is None or (type(v) is int and v >= 1) for v in common[field]),
                  "retrieval ranks", "source")
        blocks = [positions[:baseline], positions[baseline:]]
        blocks = [block for block in blocks if block]
        calls = record["rerankerCalls"]
        check([c["passages"] for c in calls] == [len(block) for block in blocks for _ in range(2)],
              "baseline/extra own/context call boundaries", "source")
        expected_calls = []
        def line(position):
            si, ti = position
            message = query["sessions"][ordinals[si]][ti]
            return message["speaker"] + ": " + message["text"]
        for block in blocks:
            expected_calls.append([line(position) for position in block])
            expected_calls.append(["\n".join(line((si, ti2)) for ti2 in range(ti - 1, ti + 2)
                                           if 0 <= ti2 < len(query["sessions"][ordinals[si]]))
                                   for si, ti in block])
        for call, passages in zip(calls, expected_calls):
            check(call["inputSha256"] == digest(call_bytes([query["question"], passages])),
                  "source-only exact predict inputs " + str(index), "source")
            check(tuple(call["logits"]) == NAMES and tuple(call["observedPredictMs"]) == NAMES,
                  "same export set/order per call", "source")
            for name in NAMES:
                values = call["logits"][name]
                check(len(values) == len(passages) and all(math.isfinite(v) for v in values),
                      "finite complete logits", "source")
                check(all(struct.unpack("<f", struct.pack("<f", v))[0] == v for v in values),
                      "saved logits preserve exact float32 values", "source")
                ms = call["observedPredictMs"][name]
                check(math.isfinite(ms) and ms >= 0, "finite predict observation", "source")
                observations["predictObservationMs"][name].append(ms)
            observations["onnxBatchesPerExport"] += math.ceil(len(passages) / 16)
            observations["logitsPerExport"] += len(passages)
        check(tuple(record["exportFeatures"]) == NAMES, "all export feature set/order", "source")
        for name in NAMES:
            f = record["exportFeatures"][name]
            check(set(f) == set(common), "export feature keys", "source")
            check(all(f[key] == common[key] for key in common if key not in ("own", "context")),
                  "shared candidate/embedding/lexical geometry", "source")
            for field, parity in (("own", 0), ("context", 1)):
                flattened = [v for call in calls[parity::2] for v in call["logits"][name]]
                check(f[field] == flattened, name + " exact own/context mapping", "source")
            if name == "control":
                check(f == common, "control feature parity", "source")
            chosen = [[ordinals[si], ti] for si, ti in independently_rank(f, cap)]
            receipt = rankings["candidates"][name][offset]
            check(receipt == {"index": index, "sourceMessages": count, "effectiveCap": cap,
                              "sourceAudit": True, "coordinates": chosen}, "independent complete rank reconstruction", "source")
            check(len(chosen) <= cap and len({tuple(p) for p in chosen}) == len(chosen),
                  "unique ranked output/cap", "source")
            independently_rebuilt[name].append(chosen)
        old_chosen = [[previous["originalOrdinals"][si], ti]
                      for si, ti in independently_rank(previous["features"], previous["effectiveCap"])]
        independently_rebuilt["historical"].append(old_chosen)
        for field in common:
            observations["historicalFeatureFieldExactQueries"][field] += int(common[field] == previous["features"][field])
        observations["sharedPredictCalls"] += len(calls)
        observations["candidatePositions"] += n
        observations["queryBlockPatterns"][str([len(b) for b in blocks])] += 1
        for k, f in (("indexLatencyMs", "indexLatencyMs"), ("sharedFeatureLatencyMs", "featureLatencyMs")):
            check(math.isfinite(record[f]) and record[f] >= 0, "finite shared feature cost", "source")
            observations[k].append(record[f])
    observations["predictCallsPerExport"] = observations["sharedPredictCalls"]
    observations["totalPredictCallsAcrossThreeExports"] = 3 * observations["sharedPredictCalls"]
    observations["totalOnnxBatchesAcrossThreeExports"] = 3 * observations["onnxBatchesPerExport"]
    observations["totalLogitsAcrossThreeExports"] = 3 * observations["logitsPerExport"]
    check(observations["messages"] == 4822, "complete development source denominator", "source")
    check(all(len(rankings["candidates"][name]) == 105 for name in NAMES), "all 315 original rank rows", "source")
    for label in ("queryBlockPatterns", "historicalFeatureFieldExactQueries"):
        observations[label] = dict(observations[label])
    return sources, indices, independently_rebuilt, observations, rankings


def query_metrics(row, k):
    gold = set(row["relevantIds"])
    top = list(dict.fromkeys(row["retrievedIds"]))[:k]
    relevant_positions = [i + 1 for i, source_id in enumerate(top) if source_id in gold]
    found, total = len(relevant_positions), len(gold)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(total, k)))
    return {"hitRate": int(found > 0 and total > 0),
            "evidenceRecall": found / total if total else 0,
            "allEvidenceRecall": int(total > 0 and found >= total),
            "precision": found / len(top) if top else 0,
            "mrr": 1 / relevant_positions[0] if relevant_positions else 0,
            "ndcg": sum(1 / math.log2(i + 1) for i in relevant_positions) / ideal if ideal else 0,
            "scoredDepth": len(top), "relevantInTop": found}


def aggregate(rows):
    per_question = [{**row, "relevantRetrievedAt5": query_metrics(row, 5)["relevantInTop"],
                     "relevantRetrievedAt10": query_metrics(row, 10)["relevantInTop"]} for row in rows]
    scoreable = [row for row in rows if row["relevantIds"]]
    n = len(scoreable)
    out = {"perQuestion": per_question}
    for k in (5, 10):
        values = [query_metrics(row, k) for row in scoreable]
        metrics = {key: sum(v[key] for v in values) / n
                   for key in ("hitRate", "evidenceRecall", "allEvidenceRecall", "precision", "mrr", "ndcg")}
        found = sum(v["relevantInTop"] for v in values)
        metrics.update(evidenceRecallMicro=found / sum(len(row["relevantIds"]) for row in scoreable),
                       precisionMicro=found / sum(v["scoredDepth"] for v in values), questionCount=n)
        out["at" + str(k)] = metrics
    out["perCategory"] = {}
    mappings = {"hitAt10": "hitRate", "evidenceRecallAt10": "evidenceRecall",
                "allEvidenceRecallAt10": "allEvidenceRecall", "precisionAt10": "precision",
                "mrr": "mrr", "ndcgAt10": "ndcg"}
    for category in sorted({row["category"] for row in scoreable}):
        values = [query_metrics(row, 10) for row in scoreable if row["category"] == category]
        out["perCategory"][category] = {"questionCount": len(values), **{
            name: sum(v[key] for v in values) / len(values) for name, key in mappings.items()}}
    out["latency"] = {"p50": 0, "p95": 0, "mean": 0}
    return out


def paired(rows, reference):
    counts = {"at" + str(k): {m: {"wins": 0, "losses": 0, "ties": 0} for m in PRIMARY} for k in (5, 10)}
    changed, wins, losses = [], [], []
    for i, (row, previous) in enumerate(zip(rows, reference)):
        check(all(row[key] == previous[key] for key in ("questionId", "category", "relevantIds")),
              "paired evaluator/gold identity", "score")
        item = {"index": i, "questionId": row["questionId"], "category": row["category"],
                "relevantIds": row["relevantIds"], "referenceIds": previous["retrievedIds"],
                "candidateIds": row["retrievedIds"],
                "prefix5Changed": row["retrievedIds"][:5] != previous["retrievedIds"][:5], "delta": {}}
        if row["retrievedIds"] != previous["retrievedIds"]:
            changed.append(item)
        if not row["relevantIds"]:
            continue
        for k in (5, 10):
            a, b = query_metrics(row, k), query_metrics(previous, k)
            item["delta"]["at" + str(k)] = {m: a[m] - b[m] for m in PRIMARY}
            for m in PRIMARY:
                counts["at" + str(k)][m]["wins" if a[m] > b[m] else "losses" if a[m] < b[m] else "ties"] += 1
        if any(item["delta"]["at10"][m] > 0 for m in PRIMARY):
            wins.append(item)
        if any(item["delta"]["at10"][m] < 0 for m in PRIMARY):
            losses.append(item)
    return {"paired": counts, "orderedRankingChanged": len(changed),
            "firstFiveChanged": sum(item["prefix5Changed"] for item in changed),
            "changed": changed, "wins": wins, "losses": losses}


def relevance_changes(rows, previous):
    result = {"inputQuestions": len(rows), "scoreableQuestions": sum(bool(r["relevantIds"]) for r in rows)}
    for k in (5, 10):
        count = Counter({key: 0 for key in ("orderedChanged", "membershipChanged", "orderOnlyChanged",
                       "goldMembershipChanged", "goldRankChanged", "relevancePatternChanged",
                       "changedWithEmptyGold", "changedWithScoreableGold", "changedOnlyIrrelevantItems")})
        details = []
        for row, before in zip(rows, previous):
            current_top, old_top = row["retrievedIds"][:k], before["retrievedIds"][:k]
            gold = set(row["relevantIds"])
            old_ranks = {source_id: i + 1 for i, source_id in enumerate(old_top) if source_id in gold}
            new_ranks = {source_id: i + 1 for i, source_id in enumerate(current_top) if source_id in gold}
            changed = current_top != old_top
            members = set(current_top) != set(old_top)
            gold_members = set(old_ranks) != set(new_ranks)
            gold_ranks = old_ranks != new_ranks
            pattern = [source_id in gold for source_id in old_top] != [source_id in gold for source_id in current_top]
            count["orderedChanged"] += changed
            count["membershipChanged"] += members
            count["orderOnlyChanged"] += changed and not members
            count["goldMembershipChanged"] += gold_members
            count["goldRankChanged"] += gold_ranks
            count["relevancePatternChanged"] += pattern
            count["changedWithEmptyGold"] += changed and not gold
            count["changedWithScoreableGold"] += changed and bool(gold)
            count["changedOnlyIrrelevantItems"] += changed and not gold_ranks
            if changed:
                details.append({"questionId": row["questionId"], "scoreable": bool(gold),
                                "membershipChanged": members, "referenceGoldRanks": old_ranks,
                                "candidateGoldRanks": new_ranks, "referenceIds": old_top,
                                "candidateIds": current_top,
                                "delta": {key: query_metrics(row, k)[key] - query_metrics(before, k)[key]
                                          for key in ("hitRate", "evidenceRecall", "allEvidenceRecall", "mrr", "ndcg")}})
        result["at" + str(k)] = {**dict(count), "changedRows": details}
    return result


def gate(score, control, history, name):
    nr = lambda a, b: all(a[m] >= b[m] - TOL for m in PRIMARY)
    tests = {"at10VsFresh": nr(score["at10"], control["at10"]),
             "at10VsHistorical": nr(score["at10"], history["at10"]),
             "at5VsFresh": nr(score["at5"], control["at5"]),
             "at5VsHistorical": nr(score["at5"], history["at5"]),
             "strictAt10GainVsFresh": any(score["at10"][m] > control["at10"][m] + TOL for m in PRIMARY)}
    return {"checks": tests, "passed": name != "control" and all(tests.values())}


def runtime_phase(plan, run, env):
    preflight = read(PORTABLE / "preflight-runtime.json.gz")
    actual_files = read(run / "runtime-files.json.gz")
    check(preflight["runtime"] == actual_files["runtime"] == plan["runtimeFingerprint"],
          "preflight/runtime/frozen fingerprint equality", "runtime")
    check(preflight["installedFiles"] == actual_files["installedFiles"],
          "preflight and actual installed file manifests identical", "runtime")
    check(preflight["modelInferenceCalls"] == 0, "preflight declares zero inference", "runtime")
    check(datetime.fromisoformat(preflight["observedAt"]) < datetime.fromisoformat(plan["frozenBeforeInferenceAt"]),
          "preflight before final freeze", "runtime")
    site = env / "lib/python3.12/site-packages"
    summaries = {}
    for package, entries in actual_files["installedFiles"].items():
        check([r["path"] for r in entries] == sorted(set(r["path"] for r in entries)),
              "installed manifest order/unique", "runtime")
        for entry in entries:
            check(info(site / entry["path"]) == {"bytes": entry["bytes"], "sha256": entry["sha256"]},
                  "actual installed bytes " + package + "/" + entry["path"], "runtime")
        summary = {"version": plan["runtimeFingerprint"]["packageFingerprints"][package]["version"],
                   "files": len(entries), "bytes": sum(e["bytes"] for e in entries),
                   "installedFilesSha256": digest(canonical(entries))}
        check(summary == plan["runtimeFingerprint"]["packageFingerprints"][package],
              "actual package aggregate fingerprint", "runtime")
        summaries[package] = summary
    for rel, expected in plan["coreSourceHashes"].items():
        check(sha(site / "memory_book" / rel) == expected, "installed core " + rel, "runtime")
    for key in ("pythonExecutable", "nativeBinary"):
        check(sha(Path(actual_files["locations"][key])) == plan["runtimeFingerprint"][key + "Sha256"],
              "current executable hash " + key, "runtime")
    return {"fileManifestsEqual": True, "actualFilesRehashed": sum(v["files"] for v in summaries.values()),
            "packages": summaries, "installedCoreSources": len(plan["coreSourceHashes"]),
            "pythonAndNativeRehashed": True, "fingerprint": plan["runtimeFingerprint"],
            "limitations": "Current bytes and recorded preflight/execution identities agree; no syscall trace or fresh model session was created."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=WORK / "r7-development-1")
    parser.add_argument("--scored", type=Path, default=WORK / "r7-development-scored")
    parser.add_argument("--execution", type=Path, default=WORK / "r7-execution")
    parser.add_argument("--cache", type=Path, default=WORK / "r7-convomem-inputs")
    parser.add_argument("--models", type=Path, default=WORK / "r7-models")
    parser.add_argument("--environment", type=Path, default=WORK / "r7-env")
    args = parser.parse_args()
    plan_file = PORTABLE / "plan.json"
    plan = read(plan_file)
    check(sha(plan_file) == PLAN_SHA, "frozen plan exact identity", "provenance")
    archive = deterministic_archive(args.run, args.scored, args.execution)
    source_pins = {**plan["sourceHashes"], str(plan_file.relative_to(REPO)): PLAN_SHA}
    published = git_blob_hashes(source_pins)
    for relative, expected in source_pins.items():
        check(sha(REPO / relative) == published[relative]["sha256"] == expected,
              "frozen local/published source " + relative, "provenance")
    check(len(plan["sourceHashes"]) == 76 and len(plan["coreSourceHashes"]) == 32,
          "complete pinned source closure", "provenance")
    inputs = plan["inputs"]
    pinned_inputs = [
        (args.cache / "source-only.json", inputs["sourceOnlySha256"]),
        (args.cache / "source-manifest.json", inputs["sourceManifestSha256"]),
        (args.cache / "official/scripts/lib/bench-metrics.ts", inputs["scorerSha256"]),
        (OLD / "development-freeze.json", inputs["featureFreezeSha256"]),
        (OLD / "development/features.jsonl.gz", inputs["featureSha256"]),
        (PORTABLE / "preflight-runtime.json.gz", plan["preflightRuntimeSha256"]),
        (PORTABLE / "models.json", plan["modelCatalogSha256"])]
    input_hashes = {str(path.relative_to(WORK)): pin(path, {"sha256": expected}, str(path.name))
                    for path, expected in pinned_inputs}
    manifest = read(args.cache / "source-manifest.json")
    check(manifest["revision"] == inputs["datasetRevision"] and
          manifest["officialCommit"] == inputs["scorerCommit"], "original dataset/scorer revisions", "provenance")
    for relative, expected in manifest["officialFiles"].items():
        path = args.cache / "official" / relative
        input_hashes[str(path.relative_to(WORK))] = pin(path, expected, "official source " + relative)
    for expected in manifest["rawFiles"]:
        path = args.cache / "raw" / (expected["category"] + ".json")
        input_hashes[str(path.relative_to(WORK))] = pin(path, expected, "original raw category " + expected["category"])
    input_hashes[str((args.cache / "dataset-card.md").relative_to(WORK))] = pin(
        args.cache / "dataset-card.md", manifest["datasetCard"], "dataset card")
    model_hashes = {}
    for model in plan["models"]:
        for name, expected in model["files"].items():
            path = args.models / model["directory"] / name
            model_hashes[str(path.relative_to(args.models))] = pin(path, expected, "model " + str(path))
    for expected in plan["embedding"]["files"]:
        path = args.models / "embedding" / expected["path"]
        model_hashes[str(path.relative_to(args.models))] = pin(path, expected, "embedding " + str(path))
    check(plan["embedding"] == read(OLD / "development-freeze.json")["models"]["embedding"],
          "original embedding policy retained", "provenance")
    runtime = runtime_phase(plan, args.run, args.environment)
    start, complete = read(args.run / "started.json"), read(args.run / "completion.json")
    check(all(complete[key] == value for key, value in start.items()), "start/completion common identity", "execution")
    check(complete["planSha256"] == PLAN_SHA and complete["runtimeFingerprint"] == runtime["fingerprint"]
          and complete["runtime"] == plan["runtime"], "execution frozen runtime identity", "execution")
    check(complete["runtimeFilesSha256"] == sha(args.run / "runtime-files.json.gz"), "runtime receipt hash", "execution")
    check(complete["sourceOnlySha256"] == inputs["sourceOnlySha256"], "source receipt hash", "execution")
    check(complete["featuresSha256"] == sha(args.run / "features.jsonl.gz")
          and complete["rankingsSha256"] == sha(args.run / "rankings.json"), "output receipt hashes", "execution")
    for name, settings in complete["actualSessionSettings"].items():
        check(settings == {"providers": ["CPUExecutionProvider"], "providerOptions": {"CPUExecutionProvider": {}},
              "intraOpThreads": 1 if name == "embedding" else 2, "interOpThreads": 1,
              "executionMode": "ExecutionMode.ORT_SEQUENTIAL",
              "graphOptimizationLevel": "GraphOptimizationLevel.ORT_ENABLE_ALL"},
              "actual recorded session settings " + name, "execution")
    check(set(complete["actualSessionSettings"]) == {*NAMES, "embedding"}, "all four actual sessions", "execution")
    check(complete["status"] == "COMPLETE_PAIRED_DEVELOPMENT_105" and complete["scoringExecuted"] is False
          and complete["perModelEndToEndLatencyMeasured"] is False, "paired source-only run status", "execution")
    check(datetime.fromisoformat(plan["frozenBeforeInferenceAt"]) < datetime.fromisoformat(start["startedAt"]),
          "final plan frozen before development", "execution")
    processes = read(args.execution / "process-exits.json")
    check([p["stage"] for p in processes] == ["local-cpu-probe", "development", "scoring"],
          "one probe, one paired development, one scorer process", "execution")
    check(all(p["sourceCommit"] == COMMIT and p["exitCode"] == 0 for p in processes),
          "published source and clean process exits", "execution")
    check(datetime.fromisoformat(processes[2]["startedAt"]) > datetime.fromisoformat(processes[1]["completedAt"]),
          "evaluation scoring starts after ranking process exits", "execution")
    check("--source-input" in processes[1]["argv"] and
          all("evaluation-only" not in arg for arg in processes[1]["argv"]), "separate source-only invocation", "execution")
    sources, indices, rebuilt, feature_observations, rankings = source_phase(plan, args.run, args.cache)
    check(rankings["executionId"] == start["executionId"] and
          rankings["planSha256"] == PLAN_SHA and rankings["featuresSha256"] == complete["featuresSha256"]
          and complete["developmentIndices"] == indices, "reconstructed ranking identity", "execution")
    source_checks_completed = sum(checks.values())

    # Evaluation begins only after the complete source-only reconstruction.
    evaluation_path = args.cache / "evaluation-only.json"
    history_path = OLD / "development-scored/mix025-protected5.json.gz"
    input_hashes[str(evaluation_path.relative_to(WORK))] = pin(evaluation_path, {"sha256": inputs["evaluationOnlySha256"]}, "evaluation")
    input_hashes[str(history_path.relative_to(WORK))] = pin(history_path, {"sha256": inputs["historicalScoreSha256"]}, "history")
    evaluation, history = read(evaluation_path), read(history_path)["officialScore"]
    check(len(evaluation) == 525 and sum(bool(e["relevantIds"]) for e in evaluation) == 387,
          "full cached evaluator population is historical/public, not a fresh full trial", "score")
    rows = {name: [] for name in rebuilt}
    category_population = {}
    for offset, index in enumerate(indices):
        source, evaluator = sources[index], evaluation[index]
        coordinates = [[si, ti] for si, session in enumerate(source["sessions"]) for ti in range(len(session))]
        check(evaluator["coordinates"] == coordinates and len(evaluator["sourceIds"]) == len(coordinates)
              and len(set(evaluator["sourceIds"])) == len(coordinates), "original source-ID bijection", "score")
        check(all(source_id.rsplit(":", 1)[1] == str(i) for i, source_id in enumerate(evaluator["sourceIds"])),
              "official IDs use global message ordinal", "score")
        mapping = dict(zip(map(tuple, coordinates), evaluator["sourceIds"]))
        population = category_population.setdefault(evaluator["category"], {"inputs": 0, "scoreable": 0, "emptyGold": 0, "messages": 0})
        population["inputs"] += 1
        population["scoreable"] += bool(evaluator["relevantIds"])
        population["emptyGold"] += not evaluator["relevantIds"]
        population["messages"] += len(coordinates)
        for name in rows:
            rows[name].append({"questionId": evaluator["questionId"], "category": evaluator["category"],
                               "relevantIds": evaluator["relevantIds"],
                               "retrievedIds": [mapping[tuple(pos)] for pos in rebuilt[name][offset]]})
    check(len(rows["control"]) == 105 and sum(bool(r["relevantIds"]) for r in rows["control"]) == 76,
          "105 complete inputs / 76 scoreable / 29 empty gold", "score")
    calculated = {name: aggregate(value) for name, value in rows.items()}
    eq_tree(calculated["historical"], history, "historical independent feature/rank/score reproduction")
    node = os.environ.get("CODEX_PRIMARY_RUNTIME_NODE", "node")
    official_script = args.cache / "official/scripts/lib/bench-metrics.ts"
    node_program = """import fs from 'node:fs'; import {pathToFileURL} from 'node:url';
const {aggregateMetrics}=await import(pathToFileURL(process.argv[1]));
const inputs=JSON.parse(fs.readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,aggregateMetrics(v)]))));"""
    official = json.loads(subprocess.check_output([node, "--input-type=module", "-e", node_program, str(official_script)],
                                                 input=call_bytes(rows)))
    for name in rows:
        eq_tree(calculated[name], official[name], name + " independent arithmetic vs official module")
    rescore_raw = call_bytes(official)
    (HERE / "official-rescore.json.gz").write_bytes(gzip.compress(rescore_raw, compresslevel=9, mtime=0))
    reports = {name: read(args.scored / (name + ".json.gz")) for name in NAMES}
    summary = read(args.scored / "summary.json")
    comparisons, gates = {}, {}
    for name in NAMES:
        report = reports[name]
        eq_tree(official[name], report["officialScore"], name + " original official output exact", tolerance=0)
        check(report["planSha256"] == PLAN_SHA and report["rankingsSha256"] == sha(args.run / "rankings.json"),
              "scored execution identity", "score")
        check(report["sourceMessages"] == 4822 and report["inputQuestions"] == 105
              and report["scoreableQuestions"] == 76 and report["emptyGoldQuestions"] == 29,
              "scored full development denominators", "score")
        check(report["model"] == plan["models"][NAMES.index(name)]
              and report["perModelEndToEndLatencyMeasured"] is False, "model/cost identity", "score")
        for reference, report_key in (("control", "againstFreshControl"), ("historical", "againstHistoricalBest")):
            paired_result = paired(rows[name], rows[reference])
            eq_tree(paired_result, report[report_key], name + " all paired rows vs " + reference)
            comparisons[name + "_vs_" + reference] = {
                "paired": paired_result["paired"], "wins": paired_result["wins"], "losses": paired_result["losses"],
                "rankingRelevance": relevance_changes(rows[name], rows[reference])}
        gates[name] = gate(calculated[name], calculated["control"], calculated["historical"], name)
        eq_tree(gates[name], report["gate"], name + " frozen gate")
        brief = next(row for row in summary["allCandidates"] if row["name"] == name)
        for field in ("at5", "at10", "perCategory"):
            eq_tree(brief[field], official[name][field], "summary " + name + " " + field, tolerance=0)
        check(brief["scoredSha256"] == sha(args.scored / (name + ".json.gz")), "scored summary file hash", "score")
        eq_tree(brief["gate"], gates[name], "summary " + name + " gate")
        for reference_key in ("againstFreshControl", "againstHistoricalBest"):
            eq_tree(brief[reference_key], {key: report[reference_key][key]
                    for key in ("paired", "firstFiveChanged", "orderedRankingChanged")},
                    "summary " + name + " " + reference_key)
        check(brief["modelBytes"] == report["model"]["files"]["rerank.onnx"]["bytes"],
              "summary model size " + name, "score")
    check(summary["planSha256"] == PLAN_SHA and summary["rankingsSha256"] == complete["rankingsSha256"]
          and summary["scorerSha256"] == inputs["scorerSha256"]
          and summary["historicalScoreSha256"] == inputs["historicalScoreSha256"],
          "summary pinned inputs and outputs", "score")
    check(tuple(row["name"] for row in summary["allCandidates"]) == NAMES and
          summary["inputQuestions"] == 105 and summary["scoreableQuestions"] == 76
          and summary["sourceMessages"] == 4822, "summary declared order and denominators", "score")
    eq_tree(summary["historicalBestAt5"], history["at5"], "summary historical at5", tolerance=0)
    eq_tree(summary["historicalBestAt10"], history["at10"], "summary historical at10", tolerance=0)
    eligible = [name for name in NAMES if gates[name]["passed"]]
    eligible.sort(key=lambda name: (-calculated[name]["at10"]["allEvidenceRecall"],
                                   -calculated[name]["at10"]["evidenceRecall"],
                                   -calculated[name]["at10"]["hitRate"],
                                   plan["models"][NAMES.index(name)]["files"]["rerank.onnx"]["bytes"],
                                   NAMES.index(name)))
    check(not eligible and summary["status"] == "ALL_CANDIDATES_REJECTED" and summary["selected"] is None
          and summary["passingCandidates"] == [], "all declared candidates rejected under unchanged gate", "score")
    check(summary["fullEvaluation"] is False and summary["independentValidation"] is False
          and summary["perModelEndToEndLatencyMeasured"] is False, "development-only scope", "score")
    eq_tree(read(args.execution / "scoring.log"), summary, "exact scoring log/summary", tolerance=0)
    progress = [json.loads(line) for line in (args.execution / "development.log").read_text().splitlines()]
    check([p["completed"] for p in progress] == list(range(10, 101, 10)) + [105]
          and all(p["total"] == 105 for p in progress), "complete progress log", "execution")
    times = [p["elapsedSeconds"] for p in progress]
    check(times == sorted(times) and times[-1] * 1000 <= complete["durationMs"], "monotonic complete run timings", "execution")
    performance = {"pairedRunDurationMs": complete["durationMs"], "finalProgressElapsedSeconds": times[-1],
                   "developmentProcessWallSeconds": (datetime.fromisoformat(processes[1]["completedAt"]) -
                                                     datetime.fromisoformat(processes[1]["startedAt"])).total_seconds(),
                   "sourceIndexingMsSum": sum(feature_observations["indexLatencyMs"]),
                   "sharedFeatureCollectionMsSum": sum(feature_observations["sharedFeatureLatencyMs"]),
                   "sequentialPredictObservationsMsSum": {name: sum(feature_observations["predictObservationMs"][name]) for name in NAMES},
                   "perModelEndToEndLatencyMeasured": False,
                   "modelFileBytes": {m["name"]: m["files"]["rerank.onnx"]["bytes"] for m in plan["models"]},
                   "order": list(NAMES),
                   "scope": "One paired run; fixed sequential model order and shared geometry. Timings are observations, not isolated end-to-end export benchmarks."}
    # Keep concise aggregate timings here; raw per-call timings remain lossless in the archive.
    for key in ("predictObservationMs", "indexLatencyMs", "sharedFeatureLatencyMs"):
        del feature_observations[key]
    result = {"status": "PASS_INDEPENDENT_AUDIT_ALL_DEVELOPMENT_CANDIDATES_REJECTED",
              "scientificDecision": "STOP_BOTH_NEW_EXPORTS_NO_FULL_TRIALS",
              "sourceCommit": COMMIT, "planSha256": PLAN_SHA, "executionId": complete["executionId"],
              "checks": dict(checks), "totalChecks": sum(checks.values()),
              "sourceOnlyPhaseCompletedBeforeEvaluationReadAtCheck": source_checks_completed,
              "auditScript": info(Path(__file__)), "archive": archive,
              "sourcePinsVerified": len(plan["sourceHashes"]), "publishedSources": published,
              "inputHashes": input_hashes, "actualModelFiles": model_hashes, "runtime": runtime,
              "actualSessionSettings": complete["actualSessionSettings"],
              "population": {"inputs": 105, "scoreable": 76, "emptyGold": 29, "messages": 4822,
                             "categories": category_population},
              "rankingReconstruction": {"freshRows": 315, "historicalRows": 105, "allExact": True,
                                        "features": feature_observations},
              "metrics": {name: {k: official[name][k] for k in ("at5", "at10", "perCategory", "latency")} for name in rows},
              "allGates": gates, "comparisons": comparisons,
              "performance": performance, "officialRescore": info(HERE / "official-rescore.json.gz"),
              "scope": {"developmentExecutions": 1, "pairedExports": 3, "independentTrials": 0,
                        "full525Trials": 0, "newHiddenQuestions": 0, "newModelInferencesByAudit": 0,
                        "scoreTolerance": TOL, "originalOfficialOutputsExact": True},
              "limitations": [
                  "The 105 development questions and the historical 525-source cache are exposed/public; no hidden or independent validation is claimed.",
                  "Three exports share one fresh feature/candidate geometry run. They are not three independent trials.",
                  "Source coverage and model sessions are audited from immutable code, receipts, actual hashes and saved logits, without rerunning model inference or recreating the temporary per-query database.",
                  "Independent ranking is recomputed from saved raw logits. Upstream embedding/candidate/logit numerical correctness beyond their provenance is not a fresh inference reproduction.",
                  "Round6 remains failed under its original exact-prefix gate. This new export experiment has a separately frozen gate and does not amend Round6.",
                  "No export passes; no full freeze, additional full inference, independent validation, or score promotion is justified.",
                  "Two-host synthetic portability findings are separate from development quality and do not establish single-factor hardware causation or broad benchmark generalization."]}
    write_json(HERE / "audit.json", result)
    print(json.dumps({"status": result["status"], "checks": result["totalChecks"],
                      "rankingRows": 315, "historicalRankingRows": 105,
                      "archive": archive["archive"], "audit": info(HERE / "audit.json")}, indent=2))


if __name__ == "__main__":
    main()

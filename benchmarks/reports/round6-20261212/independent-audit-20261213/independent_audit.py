"""Independent arithmetic and archive audit; no model calls or original writes."""
import argparse
import collections
import datetime
import gzip
import hashlib
import json
import math
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROUND = HERE.parent
ROOT = ROUND.parents[2]
OLD = ROOT / "benchmarks/reports/round5-20261211/convomem-quality"
PRIMARY = ("hitRate", "evidenceRecall", "allEvidenceRecall")
SCALARS = (*PRIMARY, "precision", "mrr", "ndcg")
checks = []


def require(value, label):
    if not value:
        raise AssertionError(label)
    checks.append(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def equal_numeric(a, b, label):
    require(set(a) == set(b), label + ": keys")
    for key in a:
        require(abs(a[key] - b[key]) <= 1e-12, label + ": " + key)


def zip_audit(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        require(len(names) == len(set(names)), path.name + ": unique members")
        data = {name: z.read(name) for name in names}
    mapped = {}
    for line in data["SHA256SUMS"].decode().splitlines():
        expected, name = line.split(None, 1)
        name = name.strip().removeprefix("./")
        require(name not in mapped, path.name + ": unique checksum " + name)
        require(digest(data[name]) == expected, path.name + ": checksum " + name)
        mapped[name] = expected
    require(set(mapped) == set(data) - {"SHA256SUMS"}, path.name + ": complete checksums")
    return data, {"bytes": path.stat().st_size, "sha256": digest(path.read_bytes()), "members": mapped}


def single(row, k):
    gold = set(row["relevantIds"])
    ids = list(dict.fromkeys(row["retrievedIds"]))[:k]
    ranks = [rank for rank, value in enumerate(ids, 1) if value in gold]
    found = len(ranks)
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(k, len(gold)) + 1))
    return {
        "hitRate": int(bool(gold) and found > 0),
        "evidenceRecall": found / len(gold) if gold else 0,
        "allEvidenceRecall": int(bool(gold) and found == len(gold)),
        "precision": found / len(ids) if ids else 0,
        "mrr": 1 / ranks[0] if ranks else 0,
        "ndcg": sum(1 / math.log2(rank + 1) for rank in ranks) / ideal if ideal else 0,
        "found": found, "depth": len(ids),
    }


def aggregate(rows, k):
    scored = [row for row in rows if row["relevantIds"]]
    values = [single(row, k) for row in scored]
    result = {key: sum(row[key] for row in values) / len(scored) for key in SCALARS}
    found = sum(row["found"] for row in values)
    result.update(
        evidenceRecallMicro=found / sum(len(row["relevantIds"]) for row in scored),
        precisionMicro=found / sum(row["depth"] for row in values),
        questionCount=len(scored),
    )
    return result


def paired(candidate, reference):
    totals = {key: {"wins": 0, "losses": 0, "ties": 0} for key in PRIMARY}
    losses, wins = [], []
    for a, b in zip(candidate, reference):
        if not a["relevantIds"]:
            continue
        x, y = single(a, 10), single(b, 10)
        delta = {key: x[key] - y[key] for key in PRIMARY}
        for key, d in delta.items():
            totals[key]["wins" if d > 0 else "losses" if d < 0 else "ties"] += 1
        row = {"questionId": a["questionId"], "category": a["category"], "delta": delta}
        if any(v < 0 for v in delta.values()):
            losses.append(row)
        if any(v > 0 for v in delta.values()):
            wins.append(row)
    return {"totals": totals, "losses": losses, "wins": wins}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    freeze_raw = (ROUND / "full-freeze.json").read_bytes()
    freeze = json.loads(freeze_raw)
    package = ROUND / "full-recovery-20261213"
    original, original_audit = zip_audit(package / "original-48911948190.zip")
    recovered, recovered_audit = zip_audit(package / "recovered-score.zip")
    for name in ("audit.json", "correction.json", "decision.txt", "recovery_score.mjs", "summary.json"):
        require((package / name).read_bytes() == recovered[name], "published recovered copy " + name)
    correction = json.loads(recovered["correction.json"])
    require(original_audit["sha256"] == correction["zipSha256"], "original ZIP correction pin")
    require(original_audit["members"] == correction["verifiedMembers"], "all original members match correction")
    require(digest(freeze_raw) == correction["originalFreezeSha256"], "original freeze preserved")
    start, end = (json.loads(original["trial-1/" + name]) for name in ("started.json", "completion.json"))
    require(all(end[key] == value for key, value in start.items()), "start and completion identity")
    require(end["sourceCommit"] == correction["scientificSource"] == "2ead7337d2f310a9d4621dbd926d282f31ab4148", "original scientific commit")
    raw = original["trial-1/retrieval.jsonl"]
    require(digest(raw) == end["rawSha256"], "raw inference receipt hash")
    require(digest(original["trial-1/runtime.json"]) == end["runtimeSha256"], "runtime receipt hash")
    require(end["freezeSha256"] == digest(freeze_raw), "completion freeze binding")
    summary_raw = (OLD / "full-regression/summary.json").read_bytes()
    require(digest(summary_raw) == correction["actualSummarySha256"], "actual historical summary hash")
    require(freeze["parentSummarySha256"] == correction["oldRecordedSummarySha256"], "incorrect historical pin preserved")
    original_code = (ROUND / "full_score.mjs").read_text()
    bad = 'need(sha(oldSummaryRaw)===freeze.parentSummarySha256,"Historical summary changed");'
    fixed = 'need(freeze.parentSummarySha256==="' + correction["oldRecordedSummarySha256"] + '"&&sha(oldSummaryRaw)==="' + correction["actualSummarySha256"] + '","Historical summary changed (explicit receipt-pin correction)");'
    require(original_code.count(bad) == 1 and original_code.replace(bad, fixed).encode() == recovered["recovery_score.mjs"], "recovery changes exactly one pin assertion")
    require(digest(original_code.encode()) == correction["originalScoringScriptSha256"], "original scorer receipt")
    require(digest(recovered["recovery_score.mjs"]) == correction["recoveryScoringScriptSha256"], "recovery scorer receipt")
    old_raw = (OLD / "full-regression/trial-1/scored.json.gz").read_bytes()
    require(digest(old_raw) == freeze["parentReferenceSha256"], "historical reference pin")
    old = json.loads(gzip.decompress(old_raw))
    result = json.loads(recovered["scored.json"])
    raw_rows = [json.loads(line) for line in raw.splitlines()]
    rows = {"candidate": result["candidate"]["perQuestion"], "control": result["control"]["perQuestion"], "historical": old["perQuestion"]}
    require(all(len(v) == 525 for v in rows.values()) and len(raw_rows) == 525, "all 525 raw and scored rows")
    require(sum(r["sourceMessages"] for r in raw_rows) == 24696, "all original message counts")
    for i, raw_row in enumerate(raw_rows):
        a, b, prior = (rows[name][i] for name in ("candidate", "control", "historical"))
        for key in ("questionId", "category", "relevantIds"):
            require(a[key] == b[key] == prior[key], f"input {i}: unchanged {key}")
        n, cap = raw_row["sourceMessages"], raw_row["effectiveCap"]
        require(raw_row["index"] == i and n == raw_row["indexedMessages"] == raw_row["semanticSources"] and raw_row["sourceAudit"] is True, f"input {i}: original source coverage")
        require(cap == min(10, max(0, n - 1)) and raw_row["candidateCount"] <= min(n, 80), f"input {i}: budgets")
        session_ids = {}
        for row, field in ((a, "coordinates"), (b, "controlCoordinates")):
            ids, coords = row["retrievedIds"], raw_row[field]
            require(len(ids) == len(coords) <= cap and len(set(ids)) == len(ids), f"input {i}: raw/scored length uniqueness {field}")
            for source_id, (session, turn) in zip(ids, coords):
                prefix, suffix = source_id.rsplit(":", 1)
                identity = (prefix, int(suffix) - turn)
                require(0 <= int(suffix) < n and identity[1] >= 0 and session_ids.setdefault(session, identity) == identity, f"input {i}: raw/scored identity {field}")
        require(len(set(session_ids.values())) == len(session_ids), f"input {i}: distinct observed sessions")
    recomputed = {}
    for name, rr in rows.items():
        require(sum(bool(row["relevantIds"]) for row in rr) == 387, name + ": denominator")
        recomputed[name] = {}
        for k in (5, 10):
            recomputed[name][f"at{k}"] = aggregate(rr, k)
            expected = (old["metrics"] if name == "historical" else result[name])[f"at{k}"]
            equal_numeric(recomputed[name][f"at{k}"], expected, name + f": independently recomputed at{k}")
        if name != "historical":
            for row in rr:
                for k in (5, 10):
                    require(single(row, k)["found"] == row[f"relevantRetrievedAt{k}"], name + ": per-question evidence count")
            for cat, expected in result[name]["perCategory"].items():
                stats = aggregate([r for r in rr if r["category"] == cat], 10)
                mapped = {"questionCount": stats["questionCount"], "hitAt10": stats["hitRate"], "evidenceRecallAt10": stats["evidenceRecall"], "allEvidenceRecallAt10": stats["allEvidenceRecall"], "precisionAt10": stats["precision"], "mrr": stats["mrr"], "ndcgAt10": stats["ndcg"]}
                equal_numeric(mapped, expected, name + ": category " + cat)
    comparisons = {"pairedHistorical": paired(rows["candidate"], rows["historical"]), "pairedFresh": paired(rows["candidate"], rows["control"])}
    for name, value in comparisons.items():
        require(value["totals"] == result[name]["totals"], name + ": totals")
        for outcome in ("losses", "wins"):
            saved = [{key: row[key] for key in ("questionId", "category", "delta")} for row in result[name][outcome]]
            require(value[outcome] == saved, name + ": all " + outcome)
    prefix = {"orderedIdentical": 0, "orderOnlyChanged": [], "membersChanged": [], "perQuestionMetricsChanged": [], "relevantRanksChanged": []}
    for a, b in zip(rows["control"], rows["historical"]):
        x, y = a["retrievedIds"][:5], b["retrievedIds"][:5]
        if x == y:
            prefix["orderedIdentical"] += 1
        else:
            prefix["orderOnlyChanged" if set(x) == set(y) else "membersChanged"].append(a["questionId"])
        if single(a, 5) != single(b, 5):
            prefix["perQuestionMetricsChanged"].append(a["questionId"])
        gold = set(a["relevantIds"])
        if [i for i,v in enumerate(x) if v in gold] != [i for i,v in enumerate(y) if v in gold]:
            prefix["relevantRanksChanged"].append(a["questionId"])
    require(prefix["orderedIdentical"] == 434, "historical prefix parity count")
    require(all(a["retrievedIds"][:5] == b["retrievedIds"][:5] for a,b in zip(rows["candidate"],rows["control"])), "all 525 fresh protected prefixes identical")
    candidate10, control10, prior10 = (recomputed[n]["at10"] for n in ("candidate", "control", "historical"))
    gates = {"historicalNonregression": all(candidate10[k] >= prior10[k] - 1e-12 for k in PRIMARY), "historicalStrictGain": any(candidate10[k] > prior10[k] + 1e-12 for k in PRIMARY), "freshNonregression": all(candidate10[k] >= control10[k] - 1e-12 for k in PRIMARY), "historicalPrefixParity": prefix["orderedIdentical"] == 525, "freshPrefixParity": True}
    summary = json.loads(recovered["summary.json"])
    require(not all(gates.values()) and summary["status"] == "STOP_AFTER_FIRST_FULL_GATE_FAILURE" and summary["completedTrials"] == 1 and not summary["promotionAuthorized"], "original gate requires no repeats or promotion")
    actual = json.loads(original["trial-1/runtime.json"])["runtime"]
    portable = read(OLD / "portable-validation/run-1/portable-execution.json")["actualRuntime"]
    host_diff = {key: {"round5Portable": portable.get(key), "round6": actual.get(key)} for key in ("python", "nativeBinarySha256", "platform", "sqliteVersion", "cpu", "numericVersions", "packageFingerprints", "onnxBuildInfo")}
    report = {"status": "PASS_INDEPENDENT_AUDIT_CANDIDATE_REJECTED", "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(), "scientificSource": end["sourceCommit"], "originalFreezeSha256": digest(freeze_raw), "originalArchive": original_audit, "recoveredArchive": recovered_audit, "checksPassed": len(checks), "checkGroups": dict(collections.Counter(x.split(":")[0] for x in checks if not x.startswith("input "))), "metrics": recomputed, "paired": comparisons, "historicalPrefixDifferences": prefix, "gates": gates, "gatePassed": False, "repeatsAuthorized": False, "promotionAuthorized": False, "runtimeComparison": host_diff, "limits": ["No new inference; archived arithmetic and identity audit only.", "Raw source texts and complete source-ID lookup were not reconstructed. Observed coordinate-to-ID mapping, source receipts and all historical gold arrays were checked.", "Round6 raw own/context logits and complete candidate features were not archived, so precise numerical cause of host drift is not proved.", "Historical public inputs are exposed, not independent holdouts."]}
    with args.out.open("x") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(json.dumps({"status": report["status"], "checksPassed": len(checks), "metrics": {n:r["at10"] for n,r in recomputed.items()}, "prefixCounts": {k:len(v) if isinstance(v,list) else v for k,v in prefix.items()}, "gates": gates}, indent=2))


if __name__ == "__main__":
    main()

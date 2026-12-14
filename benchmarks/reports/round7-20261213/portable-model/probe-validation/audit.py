"""Audit archived synthetic cross-host observations without importing model code."""
from __future__ import annotations
import argparse
import datetime
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import stat
import struct
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
COMMIT = "2a1e4716435a14b17bce87f3c7d37483e80cd46c"
GITHUB_ZIP_SHA = "2f7a0f0a284a1011bccaade999341d2df416e44f467e7a3ae1bfce8dabefff1c"
PLAN_SHA = "6ca573be12b63d3a15aad7871d7f01484151f921903667c0e6a1d01f9f54bda7"
NAMES = ("control", "u8u8", "fp32")
checks = []


def need(value, message):
    if not value:
        raise AssertionError(message)
    checks.append(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def unpack(path, pin):
    data = path.read_bytes()
    need(len(data) == pin["bytes"] and sha(data) == pin["sha256"], "complete archive pin " + path.name)
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        need(len(set(names)) == len(names), "archive unique members " + path.name)
        need(archive.testzip() is None, "archive CRCs " + path.name)
        content = {name: archive.read(name) for name in names}
        modes = {name: stat.S_IMODE(archive.getinfo(name).external_attr >> 16) for name in names}
    return content, modes


def sign(value):
    return (value > 0) - (value < 0)


def ties_and_reversals(a, b):
    out = {"pairs": 0, "exactTiesLocal": 0, "exactTiesGithub": 0,
           "strictReversals": 0, "localTiesSplitOnGithub": 0, "githubTiesFromLocalStrict": 0}
    for i, j in itertools.combinations(range(len(a)), 2):
        x, y = sign(a[i] - a[j]), sign(b[i] - b[j])
        out["pairs"] += 1
        out["exactTiesLocal"] += int(x == 0)
        out["exactTiesGithub"] += int(y == 0)
        out["strictReversals"] += int(x * y == -1)
        out["localTiesSplitOnGithub"] += int(x == 0 and y != 0)
        out["githubTiesFromLocalStrict"] += int(x != 0 and y == 0)
    return out


def audit_observation(label, files, source, catalog, fixture):
    start = json.loads(files["started.json"])
    end = json.loads(files["completion.json"])
    settings = json.loads(files["session-settings.json"])
    need(all(end[k] == v for k, v in start.items()), label + " start/end identity")
    need(datetime.datetime.fromisoformat(end["completedAt"]) > datetime.datetime.fromisoformat(start["startedAt"]), label + " completion follows start")
    need(start["github"]["GITHUB_SHA"] == COMMIT, label + " declared source commit")
    need(end["status"] == "COMPLETE_SYNTHETIC_NUMERIC_PROBE", label + " complete status")
    need(end["models"] == list(NAMES) and end["probesEach"] == 12 and end["passagesEach"] == 164 and end["predictCalls"] == 36, label + " fixed population")
    need(end["semanticQualityScored"] is False and end["causalExplanationEstablished"] is False, label + " limited claim flags")
    for field, name in (("catalogSha256", "models.json"), ("syntheticInputSha256", "synthetic-probe.json"), ("probeSourceSha256", "cpu_probe.py"), ("runnerSourceSha256", "runner.py")):
        need(start[field] == sha(source[name]), label + " source hash " + name)
    need(files["synthetic-probe.json"] == source["synthetic-probe.json"], label + " exact synthetic fixture")
    expected_models = [{"model": model["name"], "path": name, "bytes": pin["bytes"], "sha256": pin["sha256"]}
                       for model in catalog["models"] for name, pin in model["files"].items()]
    need(start["modelFiles"] == expected_models, label + " all model file receipts")
    need(start["numericPackages"] == {"numpy": "2.4.3", "onnxruntime": "1.24.3", "tokenizers": "0.22.2"}, label + " numerical package versions")
    need(end["actualSessionSettings"] == settings and tuple(settings) == NAMES, label + " complete session settings")
    for model, session in settings.items():
        need(session["providers"] == ["CPUExecutionProvider"] and session["intraOpThreads"] == 2 and session["interOpThreads"] == 1, label + " CPU provider and threads " + model)
        need(session["executionMode"] == "ExecutionMode.ORT_SEQUENTIAL" and session["graphOptimizationLevel"] == "GraphOptimizationLevel.ORT_ENABLE_ALL", label + " session execution configuration " + model)
        need([x["type"] for x in session["inputs"]] == ["tensor(int64)"] * 3 and session["outputs"][0]["type"] == "tensor(float)", label + " tensor dtypes " + model)
    logits_raw = files["logits.jsonl"]
    need(sha(logits_raw) == end["logitsFileSha256"], label + " raw logits hash")
    rows = [json.loads(line) for line in logits_raw.splitlines()]
    expected_pairs = [(name, probe["probe_id"]) for name in NAMES for probe in fixture["probes"]]
    need([(r["model"], r["probe_id"]) for r in rows] == expected_pairs, label + " every model/probe once in fixed order")
    outputs = []
    for row, (name, probe) in zip(rows, itertools.product(NAMES, fixture["probes"])):
        tag = label + " " + name + "/" + probe["probe_id"]
        need(row["query"] == probe["query"] and row["passages"] == probe["passages"], tag + " exact source text")
        need(row["batchSizes"] == probe["expected_batch_sizes"], tag + " exact batch geometry")
        need(row["inputSha256"] == sha(encode([probe["query"], probe["passages"]])), tag + " input hash")
        logits = row["logits"]
        need(len(logits) == len(probe["passages"]) and all(math.isfinite(x) for x in logits), tag + " complete finite logits")
        need(all(struct.unpack("<f", struct.pack("<f", x))[0] == x for x in logits), tag + " exact float32 representability")
        need(row["floatHex"] == [float(x).hex() for x in logits], tag + " hexadecimal values")
        need(row["logitsSha256"] == sha(encode(logits)), tag + " logits-array hash")
        need(row["rankedPassageIndices"] == sorted(range(len(logits)), key=lambda j: (-logits[j], j)), tag + " independently rebuilt rank with index tie-break")
        outputs.append({k: row[k] for k in ("model", "probe_id", "inputSha256", "logitsSha256", "rankedPassageIndices")})
    need(end["outputs"] == outputs, label + " completion covers all output identities")
    return start, end, settings, rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model-root", type=Path)
    args = parser.parse_args()
    manifest = json.loads((HERE / "archive-manifest.json").read_bytes())
    need(manifest["sourceCommit"] == COMMIT, "manifest scientific source")
    gh, _ = unpack(HERE / "github-49070360210.zip", manifest["archives"]["github-49070360210.zip"])
    local, modes = unpack(HERE / "local-observation.zip", manifest["archives"]["local-observation.zip"])
    need(manifest["archives"]["github-49070360210.zip"] == {"bytes": 39611, "sha256": GITHUB_ZIP_SHA}, "exact supplied GitHub ZIP")
    sums = {}
    for line in gh["SHA256SUMS"].decode().splitlines():
        expected, name = line.split(None, 1)
        name = name.strip().removeprefix("./")
        need(name not in sums and sha(gh[name]) == expected, "GitHub member checksum " + name)
        sums[name] = expected
    need(set(sums) == set(gh) - {"SHA256SUMS"} and len(sums) == 10, "complete GitHub checksum coverage")
    need(set(local) == set(manifest["localFiles"]) and len(local) == 5, "complete local observation archive")
    for name, pin in manifest["localFiles"].items():
        need(len(local[name]) == pin["bytes"] and sha(local[name]) == pin["sha256"] and modes[name] == int(pin["mode"], 8), "local original bytes/mode " + name)
    need(gh["source-commit.txt"].decode().strip() == COMMIT, "GitHub source-commit file")
    source = {}
    for name, pin in manifest["sourceFiles"].items():
        rel = manifest["sourceRelativeDirectory"] + "/" + name
        data = subprocess.check_output(["git", "-C", str(ROOT), "show", COMMIT + ":" + rel])
        need(len(data) == pin["bytes"] and sha(data) == pin["sha256"], "immutable published source " + name)
        need(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == pin["gitBlob"], "Git object identity " + name)
        source[name] = data
    need(sha(source["plan.json"]) == PLAN_SHA, "published development plan context")
    catalog, fixture = json.loads(source["models.json"]), json.loads(source["synthetic-probe.json"])
    need([m["name"] for m in catalog["models"]] == list(NAMES), "fixed model order")
    need(all(m["repository"] == "cross-encoder/ms-marco-MiniLM-L6-v2" and m["revision"] == "233902d25c440f23af6f7d6e94d2946bac0bee0a" for m in catalog["models"]), "same model checkpoint")
    need(len(fixture["probes"]) == 12 and sum(len(p["passages"]) for p in fixture["probes"]) == 164, "fixed synthetic population")
    for i, probe in enumerate(fixture["probes"]):
        n = len(probe["passages"])
        need(n == (8, 16, 17)[i % 3] and probe["expected_batch_sizes"] == [min(16, n-j) for j in range(0,n,16)], "fixed probe batching " + probe["probe_id"])
    github = {name.removeprefix("observation/"): data for name, data in gh.items() if name.startswith("observation/")}
    lstart, lend, lsettings, lrows = audit_observation("local", local, source, catalog, fixture)
    gstart, gend, gsettings, grows = audit_observation("github", github, source, catalog, fixture)
    need(lstart["executionId"] != gstart["executionId"], "distinct executions")
    need(lsettings == gsettings, "identical actual session settings on both hosts")
    need(lstart["ortBuildInfo"] == gstart["ortBuildInfo"], "same declared ORT build revision")
    need(gstart["github"]["GITHUB_RUN_ID"] == "49070360210" and gstart["github"]["GITHUB_RUN_ATTEMPT"] == "1", "observed workflow run identity")
    need(any("vnni" in flag for flag in lstart["cpu"]["cpuFlags"]) and not any("vnni" in flag for flag in gstart["cpu"]["cpuFlags"]), "observed VNNI flag distinction")
    download = json.loads(gh["download-receipt.json"])
    need(download["catalogSha256"] == sha(source["models.json"]) and download["embeddingDownloaded"] is False and download["modelInferenceCalls"] == 0, "download scope and catalog")
    received = [{k: r[k] for k in ("model", "path", "bytes", "sha256")} for r in download["files"]]
    need(received == gstart["modelFiles"], "download receipts match actual probe model receipts")
    model_rehashed = []
    if args.model_root:
        for model in catalog["models"]:
            for name, pin in model["files"].items():
                file = args.model_root / model["directory"] / name
                h = hashlib.sha256()
                with file.open("rb") as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        h.update(block)
                need(file.stat().st_size == pin["bytes"] and h.hexdigest() == pin["sha256"], "independent local actual model bytes " + model["name"] + "/" + name)
                model_rehashed.append({"model": model["name"], "path": name, "bytes": pin["bytes"], "sha256": h.hexdigest()})
    reports = {}
    for model in NAMES:
        probes, absolute_all, signed_all = [], [], []
        for left, right in zip(lrows, grows):
            if left["model"] != model:
                continue
            need(left["model"] == right["model"] and left["probe_id"] == right["probe_id"] and left["inputSha256"] == right["inputSha256"], "paired model/input identity")
            a, b = left["logits"], right["logits"]
            signed = [Fraction.from_float(y) - Fraction.from_float(x) for x,y in zip(a,b)]
            absolute = [abs(x) for x in signed]
            absolute_all.extend(absolute); signed_all.extend(signed)
            ar, br = left["rankedPassageIndices"], right["rankedPassageIndices"]
            probes.append({"probeId": left["probe_id"], "logits": len(a),
                           "maxAbsoluteDifference": float(max(absolute)), "meanAbsoluteDifference": float(sum(absolute) / len(absolute)),
                           "float32BitEqual": sum(struct.pack("<f",x) == struct.pack("<f",y) for x,y in zip(a,b)),
                           "floatHexEqual": sum(float(x).hex() == float(y).hex() for x,y in zip(a,b)),
                           "orderedRankChanged": ar != br, "top1Changed": ar[0] != br[0],
                           "top5OrderChanged": ar[:5] != br[:5], "top5MembersChanged": set(ar[:5]) != set(br[:5]),
                           "localRank": ar, "githubRank": br, "pairRelations": ties_and_reversals(a,b),
                           "absoluteDifferences": [float(x) for x in absolute]})
        need(len(probes) == 12 and len(absolute_all) == 164, model + " exact paired denominator")
        relations = {key: sum(row["pairRelations"][key] for row in probes) for key in probes[0]["pairRelations"]}
        reports[model] = {"pairedLogits": 164, "probes": 12,
                          "maxAbsoluteDifference": float(max(absolute_all)),
                          "maxAbsoluteDifferenceExactFraction": str(max(absolute_all)),
                          "meanAbsoluteDifference": float(sum(absolute_all) / 164),
                          "meanAbsoluteDifferenceExactFraction": str(sum(absolute_all) / 164),
                          "meanSignedDifferenceGithubMinusLocal": float(sum(signed_all) / 164),
                          "float32BitEqual": sum(row["float32BitEqual"] for row in probes),
                          "floatHexEqual": sum(row["floatHexEqual"] for row in probes),
                          "orderedRankChangedProbes": sum(row["orderedRankChanged"] for row in probes),
                          "top1ChangedProbes": sum(row["top1Changed"] for row in probes),
                          "top5OrderChangedProbes": sum(row["top5OrderChanged"] for row in probes),
                          "top5MembersChangedProbes": sum(row["top5MembersChanged"] for row in probes),
                          "pairRelations": relations, "perProbe": probes}
    report = {"status": "PASS_TWO_HOST_SYNTHETIC_PROBE_AUDIT", "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "auditorSha256": sha(Path(__file__).read_bytes()), "checksPassed": len(checks),
              "sourceCommit": COMMIT, "developmentPlanContextSha256": PLAN_SHA,
              "archiveManifestSha256": sha((HERE / "archive-manifest.json").read_bytes()), "archives": manifest["archives"],
              "githubChecksumsVerified": sums, "publishedSourcePins": manifest["sourceFiles"],
              "actualLocalModelFilesRehashed": model_rehashed, "observations": {"local": lstart, "github": gstart},
              "actualSessionSettings": lsettings,
              "callsPerHost": {"predictCalls": 36, "onnxForwardBatches": 48, "logitsPerExport": 164, "exports": 3},
              "comparison": reports,
              "timingObservations": {"localDurationMs": lend["durationMs"], "githubDurationMs": gend["durationMs"], "speedComparisonAuthorized": False},
              "tiePolicy": "Numerical equality defines an exact tie; ranks use descending logit then original passage index. Strict pair reversals are counted separately from tie splitting/joining; no epsilon groups are introduced.",
              "limits": ["Only one observed execution on each of two hosts and 12 predeclared synthetic probes per export.",
                         "No benchmark gold, retrieval quality, new-persona generalization or leaderboard score is evaluated.",
                         "CPU, Python build, operating system and installed-runtime artifacts may differ; the observations do not isolate a single hardware cause.",
                         "Equal ranking on these probes is not proof of bit-identical logits or universal ranking reproducibility.",
                         "The probe explicitly binds source, fixture and model catalog; the development plan hash is recorded as published context, not an additional executed quality evaluation."]}
    with args.out.open("x") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    compact = {name: {k: v for k,v in row.items() if k != "perProbe"} for name,row in reports.items()}
    print(json.dumps({"status": report["status"], "checksPassed": len(checks), "comparison": compact}, indent=2))


if __name__ == "__main__":
    main()

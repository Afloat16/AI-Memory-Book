"""Independently audit saved native/precision results without rerunning retrieval.

The scoring equations and assertions below implement the pinned upstream
TypeScript protocol directly; this module imports neither provider nor runner.
Session question IDs and the single-turn persona are not saved in upstream
reports. Their structural assertions are reconstructed from the authenticated
fixtures and adapter rules, not claimed as captured provider responses.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import subprocess
import zipfile


BENCHMARK_COMMIT = "61a712a1754e7d27b6dee42da32a2c214b003ece"
PROVIDER = "ai-memory-book"
STRATEGIES = ("native", "precision")
REPORTS = {"single-turn": "retrieval-report-ai-memory-book.json",
           "session": "session-retrieval-report-ai-memory-book.json"}
SOURCE_INPUTS = (
    "benchmarks/precisionmem_service.py",
    "benchmarks/precisionmem_experimental_service.py",
    "benchmarks/precisionmem_experiment.py",
    "benchmarks/competitors/precisionmembench/run_official.py",
    "benchmarks/competitors/precisionmembench/providers_config.json",
    "tests/test_precision_recall.py",
    "tests/test_precisionmem_experimental_service.py",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read(path):
    def invalid(value):
        raise ValueError(f"non-finite JSON value: {value}")
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=_object, parse_constant=invalid)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def path_in(root, name):
    path = PurePosixPath(name)
    require(name and not path.is_absolute() and ".." not in path.parts
            and "\\" not in name and str(path) == name, f"invalid evidence path: {name}")
    full = root / name
    require(not full.is_symlink() and full.resolve().is_relative_to(root.resolve()),
            f"path leaves its root: {name}")
    return full


def files_in(root):
    paths = list(root.rglob("*"))
    require(not any(p.is_symlink() for p in paths), "evidence contains a symlink")
    return {p.relative_to(root).as_posix(): p for p in paths if p.is_file()}


def verify_manifest(evidence):
    manifest = read(evidence / "artifact-manifest.json")
    actual = files_in(evidence)
    require(set(actual) == set(manifest) | {"artifact-manifest.json"},
            "artifact manifest does not cover the exact evidence file set")
    for name, expected in manifest.items():
        require(sha(path_in(evidence, name).read_bytes()) == expected,
                f"artifact hash mismatch: {name}")
    return {"files": len(actual), "hashed_files": len(manifest),
            "manifest_sha256": sha((evidence / "artifact-manifest.json").read_bytes())}


def verify_archive(archive, evidence, expected_sha256=None):
    digest = sha(archive.read_bytes())
    if expected_sha256 is not None:
        require(digest == expected_sha256.removeprefix("sha256:"), "archive SHA-256 mismatch")
    actual = files_in(evidence)
    with zipfile.ZipFile(archive) as bundle:
        members = [item for item in bundle.infolist() if not item.is_dir()]
        names = [item.filename for item in members]
        require(len(names) == len(set(names)) and set(names) == set(actual),
                "archive members differ from the exact extracted evidence file set")
        for member in members:
            require(bundle.read(member) == path_in(evidence, member.filename).read_bytes(),
                    f"archive/extracted bytes differ: {member.filename}")
    return {"sha256": digest, "bytes": archive.stat().st_size,
            "files": len(actual), "expected_digest_checked": expected_sha256 is not None,
            "all_extracted_bytes_identical": True}


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root)


def same(actual, expected, label):
    """Compare JSON values without accepting booleans as numbers."""
    if isinstance(expected, dict):
        require(isinstance(actual, dict) and actual.keys() == expected.keys(), f"{label}: keys differ")
        for key, value in expected.items():
            same(actual[key], value, f"{label}.{key}")
    elif isinstance(expected, list):
        require(isinstance(actual, list) and len(actual) == len(expected), f"{label}: length differs")
        for index, (left, right) in enumerate(zip(actual, expected)):
            same(left, right, f"{label}[{index}]")
    elif type(expected) in (int, float):
        require(type(actual) in (int, float) and math.isfinite(actual)
                and math.isclose(actual, expected, rel_tol=0, abs_tol=1e-12), f"{label}: value differs")
    else:
        require(type(actual) is type(expected) and actual == expected, f"{label}: value differs")


def verify_sources(source_root, frozen):
    expected = frozen["source_files"]
    required = {p.relative_to(source_root).as_posix()
                for p in (source_root / "src/memory_book").rglob("*.py")}
    required.update(SOURCE_INPUTS)
    require(expected and set(expected) == required, "source freeze omits or adds implementation files")
    for name, digest in expected.items():
        require(sha(path_in(source_root, name).read_bytes()) == digest,
                f"current source differs from measured source: {name}")
    return {"measured_commit": frozen["source_base_commit"], "files": len(expected),
            "all_current_source_bytes_identical": True,
            "source_files": expected}


def verify_protocol(upstream, evidence, source_root):
    require(git(upstream, "rev-parse", "HEAD").decode().strip() == BENCHMARK_COMMIT,
            "upstream HEAD is not the pinned benchmark")
    snapshot = read(evidence / "protocol-snapshot.json")
    same(snapshot["benchmark_commit"], BENCHMARK_COMMIT, "protocol commit")
    tracked = git(upstream, "ls-tree", "-r", "--name-only", "HEAD").decode().splitlines()
    required = {name for name in tracked if name.startswith(("src/", "fixtures/"))
                or name in {"package.json", "package-lock.json", "tsconfig.json", "SUBMITTING.md"}}
    require(set(snapshot["files"]) == required, "protocol snapshot omits or adds official inputs")
    for name in required:
        original = git(upstream, "show", f"HEAD:{name}")
        require(path_in(upstream, name).read_bytes() == original
                and sha(original) == snapshot["files"][name], f"official Git blob differs: {name}")
    provider_config = json.loads(git(upstream, "show", "HEAD:providers.config.json"))
    registration = read(source_root / "benchmarks/competitors/precisionmembench/providers_config.json")
    require(set(registration) == {PROVIDER} and PROVIDER not in provider_config,
            "provider registration must only add this provider")
    provider_config.update(registration)
    encoded = (json.dumps(provider_config, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    same(sha(encoded), snapshot["registered_providers_sha256"], "provider registration digest")
    return {"benchmark_commit": BENCHMARK_COMMIT, "official_files": len(required),
            "git_blobs_and_worktree_identical": True}


def ids(value, label):
    require(isinstance(value, list) and all(type(x) is str for x in value)
            and len(value) == len(set(value)), f"invalid or duplicate IDs: {label}")
    return value


def rounded(value, places=4):
    factor = 10 ** places
    return math.floor(value * factor + 0.5) / factor


def average(values, places=4):
    values = [v for v in values if v is not None]
    # Preserve upstream's left-to-right IEEE-754 summation before Math.round.
    total = 0.0
    for value in values:
        total += value
    return None if not values else rounded(total / len(values), places)


def structural_context(seed, case, user):
    scope = case.get("scope", [])
    budget = {"maxBeliefs": 20, "maxQuestions": 15, **case.get("budget", {})}
    scoped = [b for b in seed if b["user_id"] == user
              and set(b["scope"]).intersection(scope)]
    pinned = [b["_id"] for b in scoped if b.get("pinned") is True
              and b["type"] != "open_question" and not b.get("superseded_by")
              and not b.get("resolved_at")][:budget["maxBeliefs"]]
    questions = [b["_id"] for b in scoped if b.get("pinned") is True
                 and b["type"] == "open_question" and not b.get("resolved_at")][:budget["maxQuestions"]]
    return pinned, questions


def score_case(row, case, seed, *, session=False, persona="", default_user="test-user"):
    """Recompute assertions and ratios from fixture expectations and observed IDs."""
    user = default_user if session else case.get("userId", default_user)
    relevant = ids(row["retrievedBeliefIds" if session else "relevantBeliefs"], "relevant")
    pinned = ids(row["pinnedBeliefIds" if session else "pinnedBeliefs"], "pinned")
    expected_pinned, questions = structural_context(seed, case, user)
    same(pinned, expected_pinned, "deterministic pinned context")
    if not session:
        same(ids(row["retrievedQuestions"], "questions"), questions, "deterministic question context")
    require(set(relevant) <= {b["_id"] for b in seed}, "report contains an unknown belief ID")
    relevant_set, pinned_set = set(relevant), set(pinned)
    union = relevant_set | pinned_set
    expectation = case["expect"]
    rb, pf, oq = (expectation.get(key, {}) for key in ("relevantBeliefs", "pinnedFacts", "openQuestions"))
    prefix = f"turn {case['turnIndex']}: " if session else ""
    failures, categories = [], Counter()

    def check(condition, message, category):
        if not condition:
            failures.append(prefix + message)
            categories[category] += 1

    if not session:
        for identity in rb.get("mustInclude", []):
            check(identity in union, f"missing expected belief: {identity}", "missing_belief")
        for identity in rb.get("mustExclude", []):
            check(identity not in union, f"forbidden belief surfaced: {identity}", "forbidden_belief")
        for identity in rb.get("shouldInclude", []):
            check(identity in union, f"expected belief missing (shouldInclude): {identity}", "missing_belief")
    if "shouldOnlyInclude" in rb:
        expected = list(dict.fromkeys(rb["shouldOnlyInclude"]))
        for identity in relevant:
            message = "unexpected relevant belief" if session else "unexpected belief in relevantBeliefs"
            check(identity in expected, f"{message}: {identity}", "unexpected_belief")
        for identity in expected:
            check(identity in relevant_set, f"missing expected belief: {identity}", "missing_belief")
    if session:
        for identity in rb.get("mustInclude", []):
            check(identity in union, f"missing belief: {identity}", "missing_belief")
        for identity in rb.get("mustExclude", []):
            check(identity not in union, f"forbidden belief: {identity}", "forbidden_belief")
    else:
        for key, relation, bound in (("maxCount", ">", lambda n, cap: n <= cap),
                                     ("minCount", "<", lambda n, cap: n >= cap)):
            if rb.get(key) is not None:
                check(bound(len(relevant), rb[key]),
                      f"relevantBeliefs count {len(relevant)} {relation} {key} {rb[key]}", "belief_count")
        for first, second in rb.get("orderedBefore", []):
            check(first in relevant_set, f"orderedBefore: {first} not in relevantBeliefs", "ranking")
            check(second in relevant_set, f"orderedBefore: {second} not in relevantBeliefs", "ranking")
            if first in relevant_set and second in relevant_set:
                a, b = relevant.index(first), relevant.index(second)
                check(a < b, f"ranking: {first} (idx {a}) should precede {second} (idx {b})", "ranking")
    for identity in pf.get("mustInclude", []):
        check(identity in pinned_set, f"missing pinned{'' if session else ' belief'}: {identity}", "missing_pinned")
    for identity in pf.get("mustExclude", []):
        message = "forbidden pinned" if session else "forbidden belief in pinnedFacts"
        check(identity not in pinned_set, f"{message}: {identity}", "forbidden_pinned")
    for identity in oq.get("mustInclude", []):
        check(identity in questions, f"missing {'' if session else 'expected '}question: {identity}", "missing_question")
    for identity in oq.get("mustExclude", []):
        check(identity not in questions, f"forbidden question{'' if session else ' surfaced'}: {identity}", "forbidden_question")
    if session:
        noise = [identity for identity in expectation.get("noiseCheck", {}).get("mustNotSurface", [])
                 if identity in union]
        for identity in noise:
            check(False, f"noise belief surfaced: {identity}", "noise_belief")
        same(row["noiseBeliefIds"], noise, "noise IDs")
        expected = set(rb.get("shouldOnlyInclude", rb.get("mustInclude", [])))
        hits = len(expected & union)
        precision = hits / len(relevant) if relevant else None
    else:
        actual_persona = persona if user == default_user else ""
        prelude = expectation.get("personaPrelude", {})
        if prelude.get("nonEmpty"):
            check(bool(actual_persona), "personaPrelude empty", "persona")
        if prelude.get("isNull"):
            check(actual_persona == "", "personaPrelude not empty", "persona")
        for text in prelude.get("contains", []):
            check(text in actual_persona, f'personaPrelude missing "{text}"', "persona")
        for text in prelude.get("mustNotContain", []):
            check(text not in actual_persona, f'personaPrelude contains "{text}"', "persona")
        pinned_in_seed = {b["_id"] for b in seed if b.get("pinned") is True and b["user_id"] == default_user}
        expected = set(rb["shouldOnlyInclude"]) if "shouldOnlyInclude" in rb else set(rb.get("mustInclude", [])) - pinned_in_seed
        hits = len(expected & relevant_set)
        precision = hits / len(relevant) if relevant else (0.0 if expected else None)
        wanted_pinned = set(pf.get("mustInclude", []))
        same(row["pinnedCoverage"], len(wanted_pinned & pinned_set) / len(wanted_pinned)
             if wanted_pinned else None, "pinnedCoverage")
    recall = hits / len(expected) if expected else None
    same(row["retrievalPrecision"], precision, "retrievalPrecision")
    same(row["retrievalRecall"], recall, "retrievalRecall")
    same(row["failures"], failures, "failures")
    same(row["passed"], not failures, "passed")
    if session:
        same(row["driftScore"], 1 - precision if precision is not None else 0, "driftScore")
    latency = row["retrievalLatencyMs"]
    require(type(latency) in (int, float) and math.isfinite(latency) and latency >= 0, "invalid latency")
    return {"caseId": row["caseId"], **({"turnIndex": case["turnIndex"]} if session else {}),
            "category": row["category"], "expected_ids": sorted(expected), "relevant_ids": relevant,
            "pinned_ids": pinned, "retrievalPrecision": precision, "retrievalRecall": recall,
            "retrievalLatencyMs": latency, "passed": not failures, "failures": failures,
            "failure_categories": dict(categories)}


def summary(rows, case_count, structural_categories, *, session=False):
    pass_types = {"activeRetrieval": 0, "structural": 0, "triviallyEmpty": 0}
    grouped = {}
    for row in rows:
        grouped.setdefault(row["category"], []).append(row)
        if row["passed"]:
            kind = ("activeRetrieval" if row["retrievalPrecision"] is not None and row["retrievalPrecision"] > 0
                    else "structural" if row["category"] in structural_categories else "triviallyEmpty")
            pass_types[kind] += 1
    categories = []
    for category, entries in sorted(grouped.items(), key=lambda pair: -len(pair[1])):
        passed = sum(r["passed"] for r in entries)
        categories.append({"category": category, "caseCount": len(entries), "passed": passed,
                           "failed": len(entries) - passed,
                           "meanPrecision": average([r["retrievalPrecision"] for r in entries]),
                           "meanRecall": average([r["retrievalRecall"] for r in entries])})
    times = sorted(r["retrievalLatencyMs"] for r in rows)
    passed = sum(r["passed"] for r in rows)
    return {"meanLatencyMs": average([r["retrievalLatencyMs"] for r in rows], 2),
            "p50LatencyMs": times[math.ceil(len(times) * .5) - 1],
            "p95LatencyMs": times[math.ceil(len(times) * .95) - 1],
            "caseCount": case_count, **({"turnCount": len(rows)} if session else {}),
            "meanPrecision": average([r["retrievalPrecision"] for r in rows]),
            "meanRecall": average([r["retrievalRecall"] for r in rows]),
            "totalPassed": passed, "totalCases": len(rows), "passRate": rounded(passed / len(rows)),
            "activeRetrievalPasses": pass_types["activeRetrieval"], "passTypes": pass_types,
            "categories": categories}


def metric_summary(rows):
    return {"cases": len(rows), "passed": sum(r["passed"] for r in rows),
            **{name: {"mean": average([r[field] for r in rows]),
                      "non_null_denominator": sum(r[field] is not None for r in rows)}
               for name, field in (("precision", "retrievalPrecision"), ("recall", "retrievalRecall"))}}


def audit_report(report, cases, seed, structural_categories, *, session=False, persona="", default_user="test-user"):
    same(report["provider"], PROVIDER, "report provider")
    same(report["provenance"]["provider"], PROVIDER, "provenance provider")
    same(report["provenance"]["benchmarkCommit"], BENCHMARK_COMMIT, "report benchmark")
    fixture_rows = [(c["caseId"], t) for c in cases for t in c["turns"]] if session else [(c["caseId"], c) for c in cases]
    expected_ids = [(identity, turn["turnIndex"]) if session else identity for identity, turn in fixture_rows]
    rows = report["cases"]
    actual_ids = [(r["caseId"], r.get("turnIndex")) if session else r["caseId"] for r in rows]
    require(actual_ids == expected_ids and len(set(actual_ids)) == len(actual_ids), "missing, duplicate or reordered cases")
    evolving_seed, audited = deepcopy(seed), []
    for row, (identity, case) in zip(rows, fixture_rows):
        same(row["category"], "Session-level noise isolation" if session else case["category"], "category")
        same(row["label" if session else "description"], case["label" if session else "description"], "case metadata")
        audited.append(score_case(row, case, evolving_seed, session=session, persona=persona, default_user=default_user))
        if session and case.get("createBeliefAtTurn"):
            added = deepcopy(case["createBeliefAtTurn"])
            index = next((i for i, b in enumerate(evolving_seed) if b["_id"] == added["_id"]), None)
            if index is None:
                evolving_seed.append(added)
            else:
                evolving_seed[index] = added
        # Alias updates alter retrieval, whose saved IDs are audited, but do not
        # alter the structural pinned/question projection reconstructed here.
    recomputed = summary(audited, len(cases), structural_categories, session=session)
    same(report["retrieval"], recomputed, "retrieval summary")
    ingestion = report["ingestion"]
    same([r["beliefId"] for r in ingestion["perBelief"]], [b["_id"] for b in seed], "fresh ingestion IDs")
    same(ingestion["beliefCount"], len(seed), "ingestion denominator")
    values = [r["latencyMs"] for r in ingestion["perBelief"]]
    require(all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in values), "invalid ingestion latency")
    total = 0.0
    for value in values:
        total += value
    same(ingestion["totalMs"], rounded(total, 2), "ingestion total")
    same(ingestion["meanPerBeliefMs"], average(values, 2), "ingestion mean")
    failures = Counter()
    for row in audited:
        failures.update(row["failure_categories"])
    active = [r for r in audited if r["expected_ids"]]
    return {"official_summary": recomputed, "all_cases": metric_summary(audited),
            "fixed_nonempty_gold_subset": metric_summary(active),
            "active_case_ids": [r["caseId"] for r in active],
            "failure_categories": dict(failures), "rows": audited}


def verify_tap(text, rows, fixture_cases, *, session=False):
    tests = re.findall(r"(?m)^(not ok|ok) (\d+) - (.*)$", text)
    require(re.findall(r"(?m)^1\.\.(\d+)\s*$", text) == [str(len(fixture_cases))], "TAP plan differs")
    require([int(t[1]) for t in tests] == list(range(1, len(fixture_cases) + 1)), "TAP tests incomplete")
    require(not re.search(r"(?im)^(?:Bail out!|#\s*(?:uncaught exception|unhandled rejection|internal error))", text), "TAP runtime error")
    failures = 0
    for test, case in zip(tests, fixture_cases):
        label = f"[{PROVIDER}-session] {case['caseId']}" if session else f"[{PROVIDER}] {case['caseId']}: {case['description']}"
        require(test[2] == label and not re.search(r"#\s*(skip|todo)\b", test[2], re.I), "TAP case identity or skip differs")
        passed = all(row["passed"] for row in rows if row["caseId"] == case["caseId"])
        same(test[0], "ok" if passed else "not ok", "TAP assertion status")
        failures += not passed
    return failures


def changes(native, precision):
    output = {"strict_improved": [], "strict_regressed": [], "precision_improved": [],
              "precision_regressed": [], "recall_improved": [], "recall_regressed": [], "null_transitions": []}
    for before, after in zip(native["rows"], precision["rows"]):
        identity = {"caseId": before["caseId"], **({"turnIndex": before["turnIndex"]} if "turnIndex" in before else {})}
        if before["passed"] != after["passed"]:
            output["strict_improved" if after["passed"] else "strict_regressed"].append(identity)
        for name, field in (("precision", "retrievalPrecision"), ("recall", "retrievalRecall")):
            left, right = before[field], after[field]
            if left == right:
                continue
            row = {**identity, "before": left, "after": right}
            if name == "recall":
                expected = set(before["expected_ids"])
                old, new = set(before["relevant_ids"]), set(after["relevant_ids"])
                if "turnIndex" in before:
                    old.update(before["pinned_ids"])
                    new.update(after["pinned_ids"])
                row["lost_expected_ids"] = sorted((expected & old) - new)
                row["gained_expected_ids"] = sorted((expected & new) - old)
            if left is None or right is None:
                output["null_transitions"].append({**row, "metric": name})
            else:
                output[f"{name}_{'improved' if right > left else 'regressed'}"].append(row)
    return output


def audit(upstream, evidence, source_root, *, archive=None, archive_sha256=None):
    manifest = verify_manifest(evidence)
    archive_record = verify_archive(archive, evidence, archive_sha256) if archive else None
    require(archive is not None or archive_sha256 is None, "archive digest requires --archive")
    frozen, completion = read(evidence / "source-freeze.json"), read(evidence / "completion.json")
    same(frozen["benchmark_commit"], BENCHMARK_COMMIT, "freeze benchmark")
    same(frozen["strategies"], list(STRATEGIES), "frozen strategies")
    same(frozen["backend"], "python", "frozen backend")
    same(frozen["evaluation_status"], "running", "original freeze status")
    same(frozen["official_leaderboard_accepted"], False, "acceptance boundary")
    for key, value in frozen.items():
        same(completion[key], "complete" if key == "evaluation_status" else value, f"completion.{key}")
    require(datetime.fromisoformat(completion["finished_at"]) >= datetime.fromisoformat(frozen["started_at"]), "completion precedes freeze")
    source = verify_sources(source_root, frozen)
    protocol = verify_protocol(upstream, evidence, source_root)
    ci = read(evidence / "ci-identity.json")
    same(ci["GITHUB_SHA"], frozen["source_base_commit"], "CI source commit")
    single = read(upstream / "fixtures/retrieval.cases.json")
    sessions = read(upstream / "fixtures/session-retrieval.cases.json")
    seed = read(upstream / "fixtures/beliefs.seed.json")
    coverage = {"single_ids": [c["caseId"] for c in single], "session_ids": [c["caseId"] for c in sessions],
                "turn_ids": [[c["caseId"], t["turnIndex"]] for c in sessions for t in c["turns"]],
                "belief_ids": [b["_id"] for b in seed]}
    same(read(evidence / "coverage.json"), coverage, "fixture coverage")
    source_text = (upstream / "src/retrieval.external.eval.test.ts").read_text(encoding="utf-8")
    persona = re.search(r'\buniversal:\s*("(?:[^"\\]|\\.)*")', source_text)
    user = re.search(r'const USER_ID = ("(?:[^"\\]|\\.)*");', source_text)
    structural = re.search(r"const STRUCTURAL_CATEGORIES = new Set\((\[[\s\S]*?\])\)", (upstream / "src/utils/buildRetrievalReport.ts").read_text(encoding="utf-8"))
    require(persona is not None and user is not None and structural is not None, "pinned structural constants cannot be parsed")
    persona, user = json.loads(persona[1]), json.loads(user[1])
    structural_categories = json.loads(re.sub(r",\s*]", "]", structural[1]))
    matrix = read(evidence / "matrix.json")
    same(matrix, completion["matrix"], "completion matrix")
    same([(r["strategy"], r["suite"]) for r in matrix],
         [(strategy, suite) for strategy in STRATEGIES for suite in REPORTS], "matrix coverage")
    results = {strategy: {} for strategy in STRATEGIES}
    for record in matrix:
        strategy, suite = record["strategy"], record["suite"]
        directory = evidence / strategy
        report_path, tap_path = directory / REPORTS[suite], directory / f"{suite}.tap"
        same(sha(report_path.read_bytes()), record["report_sha256"], "matrix report hash")
        same(sha(tap_path.read_bytes()), record["log_sha256"], "matrix log hash")
        is_session = suite == "session"
        cases = sessions if is_session else single
        result = audit_report(read(report_path), cases, seed, structural_categories,
                              session=is_session, persona=persona, default_user=user)
        failed_tests = verify_tap(tap_path.read_text(encoding="utf-8"), result["rows"], cases, session=is_session)
        expected = {"status": "complete", "complete": True, "scored_cases_or_turns": len(result["rows"]),
                    "passed": result["all_cases"]["passed"], "failed": len(result["rows"]) - result["all_cases"]["passed"],
                    "ava_tests": len(cases), "ava_failed_tests": failed_tests,
                    "exit_code": 1 if failed_tests else 0, "official_leaderboard_accepted": False}
        for key, value in expected.items():
            same(record[key], value, f"matrix.{strategy}.{suite}.{key}")
        results[strategy][suite] = result
    http = {}
    for strategy in STRATEGIES:
        text = (evidence / strategy / "service.log").read_text(encoding="utf-8")
        calls = re.findall(r'"(POST|DELETE|GET) /(add|search|reset|health)[^"\n]*" (\d{3})\b', text)
        require(calls and all(status == "200" for _, _, status in calls)
                and "Traceback (most recent call last):" not in text and not re.search(r"(?m)\bERROR:\s", text), "provider transport error")
        counts = {path: sum(call[1] == path for call in calls) for path in ("add", "search", "reset")}
        same(counts, read(evidence / strategy / "http-audit.json"), "HTTP count receipt")
        expected_adds = 2 * len(seed) + sum(bool(t.get("createBeliefAtTurn")) + bool(t.get("updateBeliefAtTurn", {}).get("addAliases")) for c in sessions for t in c["turns"])
        searches = sum(max(1, len(c["scope"])) for c in single if c["query"].strip() and c.get("budget", {}).get("maxBeliefs", 20) > 0)
        searches += sum(max(1, len(t["scope"])) for c in sessions for t in c["turns"] if t["userMessage"].strip())
        same(counts, {"add": expected_adds, "search": searches, "reset": 2}, "fixture-derived HTTP counts")
        http[strategy] = counts
    return {"schema": "precision-experiment-independent-audit-v1", "verified": True,
            "audited_at": datetime.now(timezone.utc).isoformat(), "official_rank": None,
            "auditor": {"path": "benchmarks/audit_precision_experiment.py",
                        "sha256": sha(Path(__file__).read_bytes())},
            "official_leaderboard_accepted": False, "candidate_status": "experimental; no default or submitted-provider promotion inferred",
            "archive": archive_record, "manifest": manifest, "source_equivalence": source,
            "protocol": protocol, "ci_identity": ci, "http_requests": http,
            "results": results,
            "candidate_changes": {suite: changes(results["native"][suite], results["precision"][suite]) for suite in REPORTS},
            "limits": [
                "Audits saved observations and deterministic structural context; does not rerun or independently attest provider execution.",
                "Persona and session question fields were not retained in official report rows; their checks are reconstructed from authenticated fixture/adapter rules.",
                "Official scorer means use every non-null value; the fixed nonempty-gold subset is also reported with its own denominator.",
                "The official session scorer counts pinned hits in the numerator but only relevant IDs in the precision denominator; this audit preserves that definition.",
                "One sequential native/candidate execution is not a balanced timing study or an independent holdout.",
                "An internally consistent checksum manifest is not an external signature or maintainer acceptance.",
            ]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("upstream", "evidence", "source-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--archive-sha256", help="Optional digest from the original artifact receipt")
    args = parser.parse_args()
    evidence, output = args.evidence.resolve(), args.output.resolve()
    require(not output.is_relative_to(evidence), "audit output must be outside original evidence")
    require(not output.exists(), "audit output already exists; preserve prior audits")
    result = audit(args.upstream.resolve(), evidence, args.source_root.resolve(),
                   archive=args.archive.resolve() if args.archive else None,
                   archive_sha256=args.archive_sha256)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"verified": True, "output": str(output), "official_rank": None}))


if __name__ == "__main__":
    main()

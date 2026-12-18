"""Run two deterministic targets locally and re-score every published bundle."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import yaml

REVISIONS = {
    "current": "a275275eb38183df564e374331cfa3e9ee33a326",
    "submitted": "42b4f94df5db19178d660cee4ee8157b2aa27c43",
    "msb": "e5abeb0c169fde2fbd8501ffa253310e52a09918",
}
PREVIOUS = "23cc46f55faa228ea8d5fca94ec7df01918e599e"
SUITE = "seven_sins_v0_1"
ROOT = Path.cwd()
BASE = ROOT / "msb"
ADAPTER = ROOT / "submitted"
MARKS = {
    "leaderboard": "f9842c8ac2707a1aab29058819ae845d514c1a7ce16edec41d7190e2c8e287ec",
    "auditability": "2a042f6fb818bc3c35ad13d739be3399cfb8801e56b86d53aae0628c6e4b1d77",
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], text=True).strip()


def validate():
    for name, rev in REVISIONS.items():
        require(git(name, "rev-parse", "HEAD") == rev, name)
        require(not git(name, "status", "--porcelain", "--untracked-files=no"), name)
    for sub in ("memorybench", "suites"):
        for path in (BASE / sub).rglob("*"):
            if path.is_file() and path.suffix != ".pyc":
                require(sha(path) == sha(ADAPTER / path.relative_to(BASE)), str(path))
    require(importlib.metadata.version("atmem") == "2.2.6", "AtMem version")
    require(sha(ROOT / "current/src/memory_book/preference_ledger.py") ==
            "e96aa332823d8f3d1181fd66795b8b84d2cea1a588fda1d13d03eb20edd541b8", "ledger")
    require(sha(ADAPTER / "memorybench/adapters/ai_memory_book.py") ==
            "205925781d7320c845793325ff83653ed8c44c25dd073a6603ab003b5bca54de", "adapter")
    for name, digest in MARKS.items():
        require(sha(BASE / f"site/leaderboard/{name}.json") == digest, name)


def rescore(folder):
    from memorybench.auditability import build_auditability_scorecard
    from memorybench.schemas import CheckResult
    from memorybench.scoring import build_scorecard

    target = yaml.safe_load((folder / "target_manifest.yaml").read_text())
    checks = [CheckResult(**json.loads(s)) for s in (folder / "checks.jsonl").read_text().splitlines()]
    score = build_scorecard(target, SUITE, checks)
    published = json.loads((folder / "scorecard.json").read_text())
    require(published["suite"] == SUITE, str(folder))
    for k in ("overall", "scenario_overall", "severity_weighted_overall"):
        require(score[k] == published[k], (folder, k))
    matrix = build_auditability_scorecard(target, folder, suite=SUITE)
    prior = json.loads((folder / "auditability_scorecard.json").read_text())
    require(matrix["overall"] == prior["overall"], str(folder))
    dimensions = {k: [v["score"], v["origin"]] for k, v in matrix["dimensions"].items()}
    require(all(prior["dimensions"][k]["score"] == v[0] for k, v in dimensions.items()), str(folder))
    return dict(checks=score["overall"], scenarios=score["scenario_overall"],
                weighted=score["severity_weighted_overall"], auditability=matrix["overall"],
                dimensions=dimensions)


def public():
    board, matrix = [json.loads((BASE / f"site/leaderboard/{s}.json").read_text()) for s in MARKS]
    audits = {r["run"]: r["overall"] for r in matrix}
    require(len(board) == len(audits) == len(matrix) == 21, "board length")
    summary = {}
    frameworks = set()
    for item in board:
        key = item["run"]
        values = rescore(BASE / "site" / key)
        require(values["checks"] == item["overall"] and
                values["scenarios"] == item["scenario_overall"] and
                values["weighted"] == item["severity_weighted_overall"] and
                values["auditability"] == audits[key], key)
        framework = item["target"]["framework"]
        frameworks.add("mem0" if framework == "autogen_mem0memory" else framework)
        summary[key] = dict(checks=values["checks"]["passed"], points=values["auditability"]["points"])
    return dict(projects=len(frameworks), runs=summary, max_points=max(v["points"] for v in summary.values()),
                perfect_checks=sum(v["checks"] == 33 for v in summary.values()))


def fresh(work):
    source = (ADAPTER / "targets/ai_memory_book.yaml").read_text()
    require(source.count(PREVIOUS) == 1, "provider revision")
    pin = work / "repinned.yaml"
    pin.write_text(source.replace(PREVIOUS, REVISIONS["current"]))
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "current/src") + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    data = {}
    for mode in ("python", "native", "atmem"):
        env["MEMORY_BOOK_TEXT_BACKEND"] = "python" if mode == "atmem" else mode
        harness, target = (BASE, BASE / "targets/atmem.yaml") if mode == "atmem" else (ADAPTER, pin)
        if mode != "atmem":
            subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                           cwd=harness, env=env, stdout=sys.stderr, check=True)
        runs = []
        for n in range(3):
            path = work / f"{mode}-{n}"
            subprocess.run([sys.executable, "-B", "-m", "memorybench.cli", "run", "--target", str(target),
                            "--suite", f"suites/{SUITE}", "--out", str(path)],
                           cwd=harness, env=env, stdout=sys.stderr, check=True)
            runs.append(rescore(path))
        require(runs[0] == runs[1] == runs[2], mode)
        data[mode] = dict(repeats=len(runs), result=runs[0])
    require(data["python"] == data["native"], "backend mismatch")
    return data


if __name__ == "__main__":
    validate()
    sys.path.insert(0, str(BASE))
    with tempfile.TemporaryDirectory() as d:
        result = dict(revisions=REVISIONS, public_sha256=MARKS, published=public(),
                      fresh_runs=fresh(Path(d).resolve()), suite=SUITE)
        print(json.dumps(result, indent=2, sort_keys=True))

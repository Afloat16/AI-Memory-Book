"""Replay one fresh public CLI run per set and policy. Keep raw reports locally."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
CANDIDATE = "72e184f0a5dade4549d17254aac91077b2784212"
TREE = "b6f46d12c444eb1fe8fa1cc39e2b51f147008dad"
SECTIONS = ["door", "updates", "time", "abstention"]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def verify(candidate, provider):
    def git(path, *args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", "-C", str(path), *args], text=True
        ).strip()

    check(git(candidate, "rev-parse", "HEAD") == CANDIDATE, "candidate pin")
    check(
        git(provider, "rev-parse", "HEAD:src/memory_book") == TREE,
        "wrong provider tree",
    )
    for root in candidate, provider:
        check(not git(root, "status", "--porcelain", "-uno"), "dirty tracked files")
    plan = json.loads(
        (candidate / "examples/ai_memory_book_report/provenance.json").read_bytes()
    )["reproduction"]
    for group in (
        "provider_sources",
        "upstream_sources",
        "candidate_sources",
        "public_inputs",
    ):
        root = (
            provider / "src/memory_book" if group == "provider_sources" else candidate
        )
        for name, expected in plan[group].items():
            check(sha256((root / name).read_bytes()).hexdigest() == expected, name)


def run(candidate, provider, output, split, door):
    target = output / f"{split}-{door}"
    target.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("ADEBENCH_")}
    env.update(
        PYTHONPATH=os.pathsep.join(map(str, [provider / "src", HERE])),
        MEMORY_BOOK_TEXT_BACKEND="native",
        ADEBENCH_TZ="UTC",
        PYTHONHASHSEED="0",
        ADEBENCH_LIVE_STATE_KEY="",
        SOURCE_NOTES_DOOR=door,
        SOURCE_NOTES_WORLD=f"sets/{split}/world.json",
    )
    cmd = [
        sys.executable,
        "-B",
        "-m",
        "adebench",
        "--adapter",
        "experiment:Local",
        "--brain",
        "local:development",
        "--door",
        door,
        "--cases",
        f"sets/{split}/cases",
        "--history",
        str(target),
        "--sections",
        *SECTIONS,
        "--no-sandbox-test",
        "--write-back",
    ]
    with (target / "cli.log").open("xb") as f:
        subprocess.run(
            cmd,
            cwd=candidate,
            env=env,
            stdout=f,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=150,
        )
    (path,) = target.glob("*.json")
    report = json.loads(path.read_bytes())
    sections = {s["name"]: s for s in report["sections"]}
    check(sections["health"]["measures"]["verified_cleanup"], "cleanup")
    check(
        report["config"]["updates_probe"] and report["config"]["write_back"],
        "missing probes",
    )
    points, weight, missing = site.core(report)
    check(weight == 55 and not missing and report["total"] == points, "coverage")
    cases = {}
    for name in [*SECTIONS, "write_back"]:
        s = sections[name]
        check(not s["counts"]["SKIP"] and not s["counts"]["ERROR"], "error/skip")
        cases[name] = [x["status"] for x in s["cases"]]
    check(len(cases["door"]) == (8 if split == "quick" else 24), "door size")
    return {
        "set": split,
        "door": door,
        "core_out_of_55": points,
        "statuses": cases,
        "age_check": sections["time"]["cases"][0]["case"],
    }


if __name__ == "__main__":
    candidate, provider, output = (Path(s).resolve() for s in sys.argv[1:])
    verify(candidate, provider)
    sys.path.insert(0, str(candidate))
    from adebench import site

    output.mkdir()
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [
            pool.submit(run, candidate, provider, output, s, d)
            for s in ["quick", "public2"]
            for d in ["dates", "dates-prune"]
        ]
        rows = [job.result() for job in jobs]
    verify(candidate, provider)
    print(
        json.dumps(
            {
                "scope": "Rejected development experiment. No submission or official ranking.",
                "candidate": CANDIDATE,
                "provider_tree": TREE,
                "runs": rows,
            },
            indent=2,
        )
    )

"""Verify submitted Git objects using local clones without modifying their refs."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRODUCT = HERE.parents[2]
PINS = {
    "MemoryStackBench": "README.md",
    "harness": "README.md",
    "adebench": "examples/ai_memory_book_report/provenance.json",
    "precisionMemBench": "wrappers/ai-memory-book/source-manifest.json",
}
WHEEL = "340579e1fabcce75a6e05d5c38fbe22601f116b055fceb3972bcd737f0f680fe"


def git(repo, *args):
    return subprocess.check_output(
        ["git", "-C", str(repo), *args],
        env=dict(os.environ, GIT_NO_LAZY_FETCH="1"),
        text=True,
    ).strip()


def require(value, name):
    if not value:
        raise ValueError(name)


def verify(checkouts):
    record = json.loads((HERE / "submissions.json").read_bytes())
    urls = [item["pr"] for item in record["pull_requests"]]
    urls.extend(item["issue"] for item in record["issues"])
    require(len(urls) == len(set(urls)), "duplicate submission")
    require(len(checkouts) == len(PINS) + 2, "expected six adapter checkouts")
    product = record["provider"]
    for commit in (product, record["ci_fix"], "HEAD"):
        require(
            git(PRODUCT, "rev-parse", commit + ":src") == record["source_tree"],
            "runtime changed",
        )
    for item in record["pull_requests"]:
        name = item["fork"].split("/")[1]
        if "tree" not in item:
            continue
        path = checkouts.pop(name)
        sha = item["head"]
        require(re.fullmatch("[0-9a-f]{40}", sha), "invalid SHA")
        require(git(path, "rev-parse", sha + "^{tree}") == item["tree"], name)
        if name in PINS:
            require(product in git(path, "show", sha + ":" + PINS[name]), name)
        elif name == "agent-memory-bench":
            pins = git(path, "show", sha + ":adapters/ai_memory_book/pins")
            require("v0.13.0/" in pins and "#sha256=" + WHEEL in pins, name)
        elif name == "coldstack":
            message = git(path, "log", "-1", "--format=%B", sha)
            require(
                re.search("^Signed-off-by: .+", message, re.MULTILINE), "DCO missing"
            )
            preview = record["preview"]
            require(git(path, "rev-parse", preview + "^{tree}") == item["tree"], name)
        print(name, sha, "ok")
    require(not checkouts, "missing submission record")


if __name__ == "__main__":
    verify(dict(arg.split("=", 1) for arg in sys.argv[1:]))

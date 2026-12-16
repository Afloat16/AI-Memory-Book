"""Read-only checks for four existing pull requests. Submission is disabled."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
TARGETS = {
    "coldstack": ("coldstack-dev/coldstack", 36),
    "ade": ("adecubed/adebench", 9),
    "memorystackbench": ("aetna000/MemoryStackBench", 2),
    "benchd": ("benchdai/harness", 7),
}


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def read_receipts():
    items = json.loads((ROOT / "submissions.json").read_bytes())
    require(set(items) == set(TARGETS), "incomplete list")
    require(len({r["commit"] for r in items.values()}) == len(items), "duplicate head")
    for name, (repo, number) in TARGETS.items():
        row = items[name]
        require(
            (row["repository_full_name"], row["number"]) == (repo, number), "wrong PR"
        )
        require(
            row["url"] == f"https://github.com/{repo}/pull/{number}", "URL mismatch"
        )
        require(
            row["head_repo_full_name"] == "Afloat16/" + repo.split("/")[1], "wrong fork"
        )
        require(
            row["head"].startswith("Afloat16:submission/ai-memory-book-"),
            "wrong branch",
        )
        require(
            row["base"] == "main" and row["state_at_creation"] == "open",
            "invalid receipt",
        )
        if name in {"benchd", "memorystackbench"}:
            patch = (ROOT / name / "adapter.patch").read_bytes()
            require(hashlib.sha256(patch).hexdigest() == row["sha256"], "patch changed")
    return items


def compare(row, current):
    require(current["html_url"] == row["url"], "unexpected PR")
    require(current["user"]["login"] == "Afloat16", "unexpected author")
    require(
        current["base"]["repo"]["full_name"] == row["repository_full_name"],
        "wrong upstream",
    )
    require(current["base"]["ref"] == row["base"], "base branch changed")
    require(current["head"]["label"] == row["head"], "changed head branch")
    require(current["head"]["sha"] == row["commit"], "changed head commit")
    return "merged" if current["merged_at"] else current["state"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="GET the four public PRs")
    args = parser.parse_args()
    rows = read_receipts()
    for name, (repo, number) in TARGETS.items():
        row = rows[name]
        state = "saved"
        if args.live:
            url = f"https://api.github.com/repos/{repo}/pulls/{number}"
            with urlopen(url, timeout=20) as response:
                state = compare(row, json.load(response))
        print(row["url"], row["commit"][:10], state)


if __name__ == "__main__":
    main()

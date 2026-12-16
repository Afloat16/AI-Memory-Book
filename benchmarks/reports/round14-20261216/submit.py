"""Maintainer convenience tool. Offline by default. No merges, edits or comments."""

import argparse
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SPECS = json.loads((ROOT / "submissions.json").read_text())
OWNER = "Afloat16"
TARGETS = {
    "coldstack": "coldstack-dev/coldstack",
    "ade": "adecubed/adebench",
    "memorystackbench": "aetna000/MemoryStackBench",
    "benchd": "benchdai/harness",
}


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def gh(*args):
    return run("gh", "api", "--hostname", "github.com", *args)


def get(path):
    return json.loads(gh(path))


def check(target):
    entry = SPECS[target]
    require(
        entry["repository_full_name"] == TARGETS[target] and entry["base"] == "main",
        "target",
    )
    owner, branch = entry["head"].split(":")
    require(owner == OWNER and branch.startswith("submission/ai-memory-book-"), "head")
    run("git", "check-ref-format", "refs/heads/" + branch)
    if "tree" in entry:
        patch = (ROOT / target / "adapter.patch").read_bytes()
        require(hashlib.sha256(patch).hexdigest() == entry["sha256"], "patch mismatch")
    return entry


def duplicate(target, entry):
    # Query the full PR list, including closed ones. Only the already merged
    # initial ADEBench adapter is expected to predate this work.
    path = "repos/" + TARGETS[target] + "/pulls?state=all&per_page=100"
    data = gh(
        path,
        "--paginate",
        "--jq",
        ".[] | [.number,.user.login,.head.label,.title,.merged_at] | @json",
    )
    for line in data.splitlines():
        number, author, head, title, merged = json.loads(line)
        if target == "ade" and number == 8 and merged:
            continue
        normalized = title.lower().replace("-", "").replace("_", "").replace(" ", "")
        if author == OWNER or head == entry["head"] or "aimemorybook" in normalized:
            raise ValueError(
                f"Possible existing submission in {TARGETS[target]}#{number}"
            )


def preflight(target, entry):
    require(get("user")["login"] == OWNER, "wrong GitHub account")
    current = get(f"repos/{TARGETS[target]}/git/ref/heads/main")
    require(
        current["object"]["sha"] == entry["upstream"],
        "upstream changed, revalidate first",
    )
    duplicate(target, entry)


def branch_sha(repo, branch):
    lines = run(
        "git",
        "ls-remote",
        "--heads",
        f"https://github.com/{repo}.git",
        f"refs/heads/{branch}",
    ).splitlines()
    require(len(lines) <= 1, "unexpected refs")
    return lines[0].split()[0] if lines else None


def fork_for(target, entry, allow_create):
    upstream = entry["repository_full_name"]
    fork = OWNER + "/" + upstream.split("/")[1]
    if allow_create:
        # gh reuses an existing fork. Never sync, replace or clone it.
        run(
            "gh",
            "repo",
            "fork",
            "https://github.com/" + upstream,
            "--clone=false",
            "--remote=false",
        )
    info = get("repos/" + fork)
    require(
        info["full_name"] == fork
        and info["fork"]
        and info["parent"]["full_name"] == TARGETS[target],
        "unexpected fork",
    )
    return fork


def verify_head(entry, fork, branch):
    head = branch_sha(fork, branch)
    require(head, "missing candidate")
    if "commit" in entry:
        require(head == entry["commit"], "existing candidate changed")
    else:
        obj = get(f"repos/{fork}/git/commits/{head}")
        require(
            obj["tree"]["sha"] == entry["tree"]
            and [p["sha"] for p in obj["parents"]] == [entry["upstream"]],
            "unexpected branch contents",
        )
    return head


def publish_patch(target, entry, branch):
    with tempfile.TemporaryDirectory() as tmp:

        def git(*args):
            return run("git", "-C", tmp, *args)

        git("init", "-q")
        git(
            "fetch",
            "--depth=1",
            "--no-tags",
            f"https://github.com/{TARGETS[target]}.git",
            "main",
        )
        require(git("rev-parse", "FETCH_HEAD") == entry["upstream"], "base changed")
        git("checkout", "-q", "--detach", "FETCH_HEAD")
        git("apply", "--index", str(ROOT / target / "adapter.patch"))
        require(git("write-tree") == entry["tree"], "patched tree mismatch")
        git("commit", "-q", "-m", entry["title"])
        require(
            git("rev-parse", "HEAD^{tree}") == entry["tree"], "committed tree changed"
        )
        fork = fork_for(target, entry, True)
        for attempt in range(4):
            try:
                existing = branch_sha(fork, branch)
                break
            except subprocess.CalledProcessError:
                if attempt == 3:
                    raise
                time.sleep(2)
        if not existing:
            git(
                "-c",
                "credential.helper=",
                "-c",
                "credential.https://github.com.helper=!gh auth git-credential",
                "push",
                f"https://github.com/{fork}.git",
                f"HEAD:refs/heads/{branch}",
            )
        verify_head(entry, fork, branch)
        return fork


def submit(target, entry):
    preflight(target, entry)
    branch = entry["head"].split(":")[1]
    if "tree" in entry:
        fork = publish_patch(target, entry, branch)
    else:
        fork = fork_for(target, entry, False)
    preflight(target, entry)
    head = verify_head(entry, fork, branch)
    pr = json.loads(
        gh(
            f"repos/{TARGETS[target]}/pulls",
            "--method",
            "POST",
            "-f",
            "head=" + entry["head"],
            "-f",
            "base=main",
            "-f",
            "title=" + entry["title"],
            "-f",
            "body=" + entry["body"],
        )
    )
    require(pr["head"]["sha"] == head, "unexpected published head, review GitHub")
    print(pr["html_url"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("targets", nargs="*", help=", ".join(TARGETS))
    parser.add_argument(
        "--submit", action="store_true", help="Create the named PRs on GitHub"
    )
    args = parser.parse_args()
    if args.submit and not args.targets:
        parser.error("explicitly name the submissions")
    if set(args.targets).difference(TARGETS) or len(set(args.targets)) != len(
        args.targets
    ):
        parser.error("unknown or duplicate target")
    plans = {name: check(name) for name in (args.targets or TARGETS)}
    for target, entry in plans.items():
        if args.submit:
            submit(target, entry)
        else:
            print(
                "Offline only",
                entry["repository_full_name"],
                entry["head"],
                entry["title"],
            )


if __name__ == "__main__":
    main()

"""Read six fresh public runs and verify them against the round 14 receipts."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import yaml

PROVIDER = "23cc46f55faa228ea8d5fca94ec7df01918e599e"
TARGET_TREE = "da8172726dc13eb275a0a2e505f759b012f65022"
VERIFIER_SHA256 = "fe908564eb54069025ba028f6d7f2426354542ed457dbf545d0e2eac3da64f76"


def check(reference: Path, fresh: Path):
    verifier = reference / "verify.py"
    if hashlib.sha256(verifier.read_bytes()).hexdigest() != VERIFIER_SHA256:
        raise ValueError("Unexpected round 14 verifier")
    subprocess.run(
        [sys.executable, "-B", str(verifier), str(fresh)], check=True, stdout=sys.stderr
    )
    hashes = json.loads((reference / "hashes.json").read_bytes())
    runs = {}
    for mode in ("python", "native"):
        for n in range(1, 4):
            key = f"{mode}-{n}"
            directory = fresh / key
            config = yaml.safe_load((directory / "target_manifest.yaml").read_bytes())
            if config["source"]["revision"] != PROVIDER:
                raise ValueError("Incorrect provider revision")
            score = json.loads((directory / "scorecard.json").read_bytes())
            audit = json.loads((directory / "auditability_scorecard.json").read_bytes())
            if score["scenario_overall"]["total"] != 5:
                raise ValueError("Unexpected scenario count")
            runs[key] = {
                "checks_passed": score["overall"]["passed"],
                "scenarios_passed": score["scenario_overall"]["passed"],
                "audit_points": audit["overall"]["points"],
            }
    return {
        "scope": "Public development runs only",
        "provider": PROVIDER,
        "target_tree": TARGET_TREE,
        "verified_shared_digest": hashes["native-1"]["stable_sha256"],
        "runs": runs,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("fresh", type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.reference, args.fresh), indent=2))

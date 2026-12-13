"""Read-only independent check of external source/data and frozen dev files."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARD = HERE.parent
ROOT = GUARD.parents[3]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    plan = json.loads((GUARD / "plan.json").read_bytes())
    checks = {}
    for label, location, key in (
        ("upstream", ROOT.parent / "r7-legal-amb", "upstream_source_hashes"),
        ("setup", ROOT.parent / "r7-legal-amb", "upstream_setup_modified_sha256"),
        ("data", ROOT.parent / "r7-legal-data/cache", "benchmark_data_hashes"),
    ):
        for relative, expected in plan[key].items():
            path = location / relative
            actual = sha(path)
            if actual != expected:
                raise ValueError("External pinned input changed: " + label + ":" + relative)
            checks[label + ":" + relative] = {
                "sha256": actual, "bytes": path.stat().st_size, "matches_plan": True
            }
    inventory = json.loads((GUARD / "files.json").read_bytes())
    for relative, identity in inventory.items():
        path = GUARD / relative
        if sha(path) != identity["sha256"] or path.stat().st_size != identity["bytes"]:
            raise ValueError("Frozen development artifact changed: " + relative)
    result = {
        "status": "PASS_EXTERNAL_PINS_AND_FROZEN_DEVELOPMENT_INVENTORY",
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "auditor_source_sha256": sha(Path(__file__)),
        "plan_sha256": sha(GUARD / "plan.json"),
        "external_pins_verified": len(checks),
        "external_pins": checks,
        "frozen_files_inventory_sha256": sha(GUARD / "files.json"),
        "frozen_development_files_unchanged": len(inventory),
        "source_anchor_audit_sha256": sha(HERE / "audit.json"),
        "retrieval_calls": 0,
        "official_scoring_calls": 0,
        "model_inference_calls": 0,
    }
    with (HERE / "source-pins.json").open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in (
        "status", "external_pins_verified", "frozen_development_files_unchanged"
    )}))


if __name__ == "__main__":
    main()

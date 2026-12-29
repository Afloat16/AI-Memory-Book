"""Compare unchanged public ADEBench Core sections in fresh isolated stores.

Run from a source checkout after building the native extension. The first
argument is ADEBench at 02784f2b66ee4b1632850fd0142fa6c64c5ccaac. The second
must be a new output directory. All full reports remain there for inspection.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2] / "src"


def run(args):
    ade, output, profile, dataset = args
    target = output / f"{profile}-{dataset}"
    target.mkdir()
    db = target / "archive.db"
    receipt = target / "import.json"
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("ADEBENCH_", "MEMORY_BOOK_"))}
    env.update(PYTHONPATH=os.pathsep.join(map(str, [SRC, HERE])), PYTHONHASHSEED="0",
               MEMORY_BOOK_TEXT_BACKEND="native", ADEBENCH_AI_MEMORY_BOOK_DB=str(db),
               ADEBENCH_TZ="UTC", ADEBENCH_LIVE_STATE_KEY="")

    def execute(*cmd):
        with (target / "run.log").open("a") as log:
            subprocess.run([sys.executable, "-B", *cmd], cwd=ade, env=env, check=True,
                           stdout=log, stderr=subprocess.STDOUT)

    execute("examples/ai_memory_book_import.py", "--set", f"sets/{dataset}",
            "--database", db, "--receipt", receipt)
    execute("-m", "adebench", "--adapter", "ade_profiles:" + profile,
            "--brain", "ai-memory-book:local", "--door", "recall",
            "--cases", f"sets/{dataset}/cases", "--history", target / "reports",
            "--sections", "door", "updates", "time", "abstention",
            "--no-sandbox-test", "--write-back")

    from memory_book import MemoryBook
    imported = json.loads(receipt.read_text())
    with MemoryBook(db) as book:
        export = book.export(project="adebench-memory")
    digest = sha256(json.dumps(export, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    if digest != imported["native_export_sha256"]:
        raise ValueError(f"source mismatch after cleanup: {target}")
    report, = (target / "reports").glob("*.json")
    result = json.loads(report.read_text())
    if result["measured_weight"] != 55 or any(result["counts"].get(k) for k in ("ERROR", "SKIP")):
        raise ValueError(f"incomplete Core evaluation: {target}")
    sections = {s["name"]: [case["status"] for case in s["cases"]]
                for s in result["sections"] if s.get("cases")}
    return dict(policy=profile, dataset=dataset, points=result["total"],
                weight=result["measured_weight"], counts=result["counts"],
                sections=sections, source_export_restored=True,
                world_sha256=imported["world_sha256"], cases_hash=result["config"]["cases_hash"])


if __name__ == "__main__":
    ade = Path(sys.argv[1]).resolve()
    output = Path(sys.argv[2]).resolve()
    output.mkdir()
    sys.path.insert(0, str(SRC))
    os.environ["MEMORY_BOOK_TEXT_BACKEND"] = "native"
    inputs = [(ade, output, policy, dataset)
              for policy in ("Native", "Snapshot", "Facts") for dataset in ("quick", "public2")]
    with ThreadPoolExecutor(max_workers=3) as pool:
        data = list(pool.map(run, inputs))
    print(json.dumps(data, indent=2))

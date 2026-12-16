"""Run paired public Core on fresh native stores. Usage: python reproduce.py PATH_TO_ADEBENCH NEW_OUTPUT_DIR"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BOOK = HERE.parents[3]
PREVIOUS = HERE.parents[1] / "round12-20261216"
UPSTREAM = "02784f2b66ee4b1632850fd0142fa6c64c5ccaac"
ADAPTERS = {"anchor": "round12_adapter:Round12Adapter", "snapshot": "snapshot_adapter:SnapshotAdapter"}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def trial(ade, output, env, arm, split, repeat):
    from adebench.ai_memory_book import DEFAULT_PROJECT
    from adebench.site import core
    from memory_book import MemoryBook

    name = f"{arm}-{split}-{repeat}"
    path = output / name
    path.mkdir()
    receipt = path / "import.json"
    report = path / "report.json"
    with tempfile.TemporaryDirectory() as directory:
        store = Path(directory) / "store.sqlite"
        history = Path(directory) / "reports"
        history.mkdir()
        env = dict(env, ADEBENCH_AI_MEMORY_BOOK_DB=str(store))

        def run(*args):
            subprocess.run([sys.executable, "-B", *args], check=True, cwd=ade,
                           env=env, stdout=subprocess.DEVNULL)

        run("examples/ai_memory_book_import.py", "--set", f"sets/{split}",
            "--database", store, "--receipt", receipt)
        run("-m", "adebench", "--adapter", ADAPTERS[arm], "--brain", "ai-memory-book:local",
            "--door", "recall", "--cases", f"sets/{split}/cases", "--history", history,
            "--sections", "door", "updates", "time", "abstention", "--no-sandbox-test", "--write-back")
        raw, = history.glob("*.json")
        report.write_bytes(raw.read_bytes())
        with MemoryBook(store) as book:
            after = book.export(project=DEFAULT_PROJECT)
            exported = json.dumps(after, ensure_ascii=False, sort_keys=True).encode()
            if sha256(exported).hexdigest() != json.loads(receipt.read_bytes())["native_export_sha256"]:
                raise ValueError(f"{name} left the source archive changed")
    data = json.loads(report.read_bytes())
    score, denominator, missing = core(data)
    sections = {s["name"]: s["counts"] for s in data["sections"] if s["counts"]}
    if (denominator != 55 or missing or data["config"]["adapter"] != ADAPTERS[arm]
            or set(sections) != {"door", "updates", "time", "abstention", "write_back"}
            or any(c["ERROR"] or c["SKIP"] for c in sections.values())):
        raise ValueError(f"{name} incomplete")
    print(name, score, denominator, sections["write_back"], flush=True)
    return dict(name=name, core=score, denominator=denominator, counts=sections,
                export_preserved=True, report_sha256=digest(report), import_sha256=digest(receipt))


def main(ade, output):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ade, text=True).strip()

    if git("rev-parse", "HEAD") != UPSTREAM or git("status", "--porcelain"):
        raise ValueError(f"require clean adebench at {UPSTREAM}")
    env = {k: v for k, v in os.environ.items() if not k.startswith("ADEBENCH_") and k != "PYTHONOPTIMIZE"}
    paths = [str(p) for p in (BOOK / "src", BOOK, ade, HERE, PREVIOUS)]
    env.update(PYTHONPATH=os.pathsep.join(paths), MEMORY_BOOK_TEXT_BACKEND="native",
               ADEBENCH_TZ="UTC", ADEBENCH_LIVE_STATE_KEY="", PYTHONHASHSEED="0")
    sys.path[:0] = paths
    os.environ["MEMORY_BOOK_TEXT_BACKEND"] = "native"
    from memory_book._text_backend import NATIVE

    sources = [BOOK / "src/memory_book/current_snapshot.py", HERE / "snapshot_adapter.py",
               PREVIOUS / "round12_adapter.py", BOOK / "src/memory_book/anchored_recall.py",
               HERE / "reproduce.py"]
    hashes = {str(p.relative_to(BOOK)): digest(p) for p in sources}
    output.mkdir()
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(trial, ade, output, env, arm, split, i)
                for i in range(1, 4) for split in ("quick", "public2") for arm in ADAPTERS]
        runs = [job.result() for job in jobs]
    if hashes != {str(p.relative_to(BOOK)): digest(p) for p in sources}:
        raise RuntimeError("provider or reproduction code changed during execution")
    result = dict(scope="public development only", evaluator=UPSTREAM, python=sys.version,
                  sqlite=sqlite3.sqlite_version, native_sha256=digest(Path(NATIVE.__file__)),
                  sha256=hashes, runs=runs)
    (output / "summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    evaluator, destination = sys.argv[1:]
    main(Path(evaluator).resolve(), Path(destination).resolve())

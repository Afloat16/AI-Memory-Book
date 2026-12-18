"""Offline PersonaMem v2 search, frozen prompt replay and official scoring.

Keep the queue and raw dataset private. No model credentials are needed.
"""
import asyncio
from collections import Counter
from contextlib import chdir, redirect_stdout
import gzip
from hashlib import sha256
import json
import multiprocessing
import os
import random
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from urllib.parse import urlparse

from personamem_v2 import pm_common as common, pm_metric as metric, pm_responses as response
from personamem_v2 import pm_search as search, pm_streaming as stream

ROOT = Path(__file__).resolve().parent.parent
FRAME = "aimemorybook"
VERSION = "book22"
TOP_K = 2000
MODEL = "local-choice"
N = 5000


def check(condition, message):
    if not condition:
        raise ValueError(message)


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(raw):
    return sha256(raw if isinstance(raw, bytes) else raw.encode()).hexdigest()


def source(root):
    data = gzip.decompress((root / "benchmark.csv.gz").read_bytes())
    with TemporaryDirectory() as folder:
        path = Path(folder) / "benchmark.csv"
        path.write_bytes(data)
        rows = search.load_benchmark_rows(path, search.load_benchmark_persona_ids(path))
    check([i for i, _ in rows] == list(range(N)), f"expected {N} benchmark questions")
    return rows, digest(data)


def history(root, rows):
    names = {Path(urlparse(r["chat_history_32k_link"]).path).name for _, r in rows}
    check(len(names) == 1, "inconsistent histories within one persona")
    name = names.pop()
    check(name.endswith(".json"), "unexpected history file type")
    return gzip.decompress((root / "history" / (name + ".gz")).read_bytes())


def prompt(entry):
    return response.PM_ANSWER_PROMPT.format(
        question=entry["question"], context=entry["search_context"], options=entry["all_options"])


def prepare_persona(args):
    root, output, pid, rows = args
    data = history(root, rows)
    with TemporaryDirectory() as folder, chdir(folder), open(os.devnull, "w") as quiet, redirect_stdout(quiet):
        os.environ["AIMEMORYBOOK_DIR"] = folder
        os.environ["AIMEMORYBOOK_READER"] = "0"
        path = Path("history.json")
        path.write_bytes(data)
        stats, completed = {}, set()
        stream.process_persona(
            pid, str(path), rows, frame=FRAME, version=VERSION, top_k=TOP_K,
            allow_empty_search=False, ingest_mode="per-chunk", max_batch_chars=0,
            wait_after_ingest=0, completed=completed, stats=stats,
            rows_by_persona={pid: rows}, restart_unit=True,
        )
        check(completed == {str(pid)} and stats["final_delete_statuses"][str(pid)] == "ok",
              "persona cleanup failed")
        records = json.loads(stream._combined_path(FRAME, VERSION).read_bytes())
        check(len(records) == len(rows), "incomplete persona")
        digests = []
        for idx, _ in rows:
            key = common.result_key_for(VERSION, idx)
            entry = common.get_single_search_entry(records, key)
            check(entry and entry["status"] == "success" and entry["persona_id"] == pid and
                  entry["row_idx"] == idx and not entry.get("reflect_answer"), "search entry mismatch")
            ctx = entry["search_context"]
            check(ctx.strip(), "empty context")
            payload = compact([ctx, entry["search_duration_ms"]]).encode()
            (output / f"{idx}.json.gz").write_bytes(gzip.compress(payload, compresslevel=1, mtime=0))
            digests.append((idx, digest(prompt(entry))))
    return pid, digest(data), digests


def prepare(root, output, workers=3):
    output.mkdir(parents=True, mode=0o700, exist_ok=True)
    check(not any(output.iterdir()), "use a fresh queue directory")
    rows, signature = source(root)
    people = stream.group_rows_by_persona(rows)
    hashes = {}
    history_hashes = {}
    jobs = [(root, output, pid, group) for pid, group in people.items()]
    with multiprocessing.get_context("spawn").Pool(workers) as pool:
        for pid, source_hash, results in pool.imap_unordered(prepare_persona, jobs):
            history_hashes[str(pid)] = source_hash
            hashes.update(results)
            if len(history_hashes) % 10 == 0:
                print("prepared", len(hashes), "of", len(rows), flush=True)
    check(len(history_hashes) == len(people) and set(hashes) == set(range(N)), "incomplete queue")
    ordered = [hashes[i] for i in range(N)]
    manifest = dict(dataset_sha256=signature, histories=dict(sorted(history_hashes.items())),
                    prompts=ordered, ordered_sha256=digest("".join(ordered)))
    (output / "manifest.json").write_text(compact(manifest) + "\n")
    print("frozen prompts", len(ordered), manifest["ordered_sha256"], flush=True)


def reconstruct(output, idx, row):
    # The harness seeds Python's random generator with the row index to shuffle
    # alternatives. Never carry that state into an answer model.
    previous = random.getstate()
    try:
        options, label = search.build_options(row["correct_answer"], row["incorrect_answers"], idx)
    finally:
        random.setstate(previous)
    ctx, ms = json.loads(gzip.decompress((output / f"{idx}.json.gz").read_bytes()))
    return common.build_search_entry(
        result_key=common.result_key_for(VERSION, idx), persona_id=int(row["persona_id"]), row_idx=idx,
        question=search.parse_user_query(row["user_query"]), category=row["pref_type"],
        all_options=options, topic=row["topic_query"], golden_answer=label, context=ctx,
        duration_ms=ms, status="success",
    )


class LocalClient:
    """Accept only the upstream single user prompt and no scoring metadata."""

    def __init__(self, reader):
        self.chat = SimpleNamespace(completions=self)
        self.reader = reader
        self.expected = None
        self.raw = None

    async def create(self, *, model, messages, temperature):
        check(model == MODEL and temperature == 0 and len(messages) == 1 and
              messages[0]["role"] == "user", "answer API contract changed")
        text = messages[0]["content"]
        check(self.expected == digest(text), "unexpected prompt or repeated answer")
        self.expected = None
        self.raw = self.reader.answer(text)
        check(isinstance(self.raw, str) and self.raw.strip(), "empty response")
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self.raw))])


async def replay(root, output, reader):
    manifest = json.loads((output / "manifest.json").read_bytes())
    rows, checksum = source(root)
    check(checksum == manifest["dataset_sha256"], "changed CSV")
    history_hashes = {str(pid): digest(history(root, group))
                      for pid, group in stream.group_rows_by_persona(rows).items()}
    check(history_hashes == manifest["histories"], "changed history")
    prompts = manifest["prompts"]
    check(len(prompts) == N and digest("".join(prompts)) == manifest["ordered_sha256"],
          "prompt manifest changed")
    check(not any((output / name).exists() for name in ("audit.jsonl", "scores.json")),
          "replay output already present")
    client = LocalClient(reader)
    semaphore = asyncio.Semaphore(1)
    data, audit = {}, []
    with open(os.devnull, "w") as quiet:
        for idx, row in rows:
            entry = reconstruct(output, idx, row)
            key = entry["key"]
            client.expected = prompts[idx]
            with redirect_stdout(quiet):
                item = await response.process_qa(
                    key, [entry], 1, client, MODEL, semaphore, frame=FRAME)
            check(item["status"] == "success" and client.expected is None and
                  item["key"] == key and key not in data, "incomplete response")
            (result,) = item["results"]
            check(result["run_id"] == 1 and type(result["is_correct"]) is bool,
                  "bad run or verdict")
            audit.append(dict(index=idx, category=item["category"], prompt_sha256=prompts[idx],
                              answer=client.raw, correct=result["is_correct"]))
            data[key] = item
            if len(data) % 500 == 0:
                print("answered", len(data), "of", len(rows), flush=True)
        with TemporaryDirectory() as folder, chdir(folder), redirect_stdout(quiet):
            path = Path(folder) / "aimemorybook_pm_grades.json"
            metric.calculate_scores(data, str(path), str(Path(folder) / "scores.xlsx"))
            scores = json.loads(path.read_bytes())
    overall = scores["metrics"]
    check(len(data) == overall["total_questions"] == N and overall["total_runs"] == N,
          "unexpected denominator")
    categories = Counter(row["category"] for row in audit)
    check(set(categories) == set(scores["category_scores"]), "missing category")

    def totals(records, expected):
        n = sum(row["correct"] for row in records)
        check(abs(n / len(records) - expected) < 1e-12, "score disagrees with audit")
        return dict(correct=n, total=len(records), percent=round(n * 100 / len(records), 6))

    summary = dict(
        overall=totals(audit, overall["accuracy"]),
        categories={k: totals([r for r in audit if r["category"] == k],
                              scores["category_scores"][k]["accuracy"]) for k in sorted(categories)},
        ordered_sha256=manifest["ordered_sha256"], dataset_sha256=checksum,
    )
    (output / "audit.jsonl").write_text("".join(compact(row) + "\n" for row in audit))
    (output / "scores.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    queue = Path(os.environ["OMNI_PM_DIR"]).resolve()
    if sys.argv[1:] == ["prepare"]:
        prepare(ROOT, queue, int(os.getenv("PM_WORKERS", "3")))
    elif sys.argv[1:] == ["replay"]:
        sys.path.insert(0, str(ROOT))
        from choice import Reader
        asyncio.run(replay(ROOT, queue, Reader()))
    else:
        raise SystemExit("use prepare or replay")

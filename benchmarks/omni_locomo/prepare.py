"""Offline OmniMemEval LoCoMo queue preparation. No model service is called."""

import argparse
import asyncio
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace

from client_factory import create_client
from locomo.locomo_common import expected_questions
from locomo.locomo_ingestion import ingest_session
from locomo.locomo_responses import process_qa
from locomo.locomo_search import search_query
from utils.prompts import JUDGE_PROMPT, JUDGE_SYSTEM_PROMPT

DATA = "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4"
MODEL = "gpt-6.2-sol"
FRAME = "aimemorybook"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def source(path):
    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == DATA, "source digest")
    rows = json.loads(raw)
    check(len(rows) == 10, "source size")
    return rows


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def ingest(rows):
    client = create_client(FRAME)
    tasks = []
    for i, row in enumerate(rows):
        archive = row["conversation"]
        info = dict(conv_idx=i, speaker_a=archive["speaker_a"], speaker_b=archive["speaker_b"],
                    speaker_a_user_id=f"locomo_exp_user_{i}_speaker_a_offline",
                    speaker_b_user_id=f"locomo_exp_user_{i}_speaker_b_offline", group_id=None)
        for n in range(35):
            key = f"session_{n}"
            if archive.get(key) is None:
                continue
            meta = dict(info, session_date=archive[key + "_date_time"] + " UTC", session_key=key)
            messages = [{k: turn[k] for k in ("speaker", "text", "blip_caption") if k in turn}
                        for turn in archive[key]]
            ingest_session(client, messages, FRAME, meta)
        for query in expected_questions(row["qa"]):
            tasks.append((len(tasks), info, query))
    check(len(tasks) == 1540, "expected official four-category coverage")
    return tasks


async def capture(**kwargs):
    check(kwargs["model"] == MODEL and kwargs["temperature"] == 0, "answer stage changed")
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="pending"))])


def prepare(task):
    index, info, query = task
    client = create_client(FRAME)
    context, duration, answer, raw = search_query(client, query, info, FRAME, top_k=2000)
    check(answer is None and raw, "unexpected direct answer or missing context")
    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=capture)))
    result = asyncio.run(process_qa(
        FRAME, {"question": query}, dict(context=context, duration_ms=duration),
        fake, MODEL, asyncio.Semaphore(1), True,
    ))
    message, = result["model_input"]
    check(result["answer"] == "pending" and message["role"] == "user", "unexpected response")
    text = message["content"]
    # Upstream _dedup_shared_context strips each shared section before joining.
    raw = raw.strip()
    check(text.count(raw) == 1 and query in text, "speaker deduplication or question mismatch")
    content = text.encode()
    check(len(content) <= 48000, "reader input exceeded ceiling")
    key = sha256(content).hexdigest()
    path = Path(os.environ["AIMEMORYBOOK_DIR"]).parent / "prompts" / f"{index:04d}.txt"
    with path.open("xb") as output:
        output.write(content)
    return dict(key=key, index=index, bytes=len(content), history_bytes=len(raw.encode()),
                history_sha256=sha256(raw.encode()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if os.getenv("OPENAI_API_KEY") or os.getenv("OPENROUTER_API_KEY"):
        raise RuntimeError("prepare without credentials")
    os.umask(0o077)
    out = args.output.resolve()
    out.mkdir(mode=0o700, parents=True)
    (out / "prompts").mkdir(mode=0o700)
    os.environ.update(AIMEMORYBOOK_DIR=str(out / "db"), AIMEMORYBOOK_READER="0",
                      AIMEMORYBOOK_DIALOGUE="1", AIMEMORYBOOK_TEN="0",
                      AIMEMORYBOOK_HALU="0", AIMEMORYBOOK_PAIRED="0")
    tasks = ingest(source(args.dataset))
    jobs = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for job in pool.map(prepare, tasks):
            check(job["index"] == len(jobs), "out-of-order result")
            jobs.append(job)
            if len(jobs) % 250 == 0:
                print("prepared", len(jobs), flush=True)
    manifest = compact(jobs)
    (out / "jobs.json").write_bytes(manifest)
    (out / "template.json").write_bytes(compact(dict(system=JUDGE_SYSTEM_PROMPT, user=JUDGE_PROMPT)))
    print("prepared", len(jobs), sha256(manifest).hexdigest())


if __name__ == "__main__":
    main()

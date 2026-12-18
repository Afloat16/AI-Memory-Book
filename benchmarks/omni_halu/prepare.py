"""Record raw prompts through the upstream ingestion, search and response APIs."""
import asyncio
from contextlib import chdir, redirect_stdout
from hashlib import sha256
import multiprocessing as mp
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from benchmarks.omni_halu.fetch import save, work
from client_factory import create_client
from halumem.hm_common import user_id_for, iter_questions, build_search_entry, STATUS_SUCCESS
from halumem.hm_responses import process_qa
from halumem.hm_streaming import add_user_sessions
from utils.prompts import HM_JUDGE_PROMPT, JUDGE_SYSTEM_PROMPT
from utils.search_helpers import dispatch_search, unpack_search_result

MODEL = "gpt-6.1-terra"
FRAME = "aimemorybook"
VERSION = "halu23"


def check(condition, message):
    if not condition:
        raise ValueError(message)


async def capture(*, model, messages, temperature):
    check(model == MODEL and temperature == 0, "answer request configuration")
    check(len(messages) == 1 and messages[0]["role"] == "user", "message format")
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="pending"))])


def stage(task):
    out, start, group, user = task
    jobs = []
    with TemporaryDirectory() as folder, open(os.devnull, "w") as quiet, chdir(folder), redirect_stdout(quiet):
        os.environ.update(AIMEMORYBOOK_DIR=folder, AIMEMORYBOOK_READER="0", AIMEMORYBOOK_PAIRED="0",
                          AIMEMORYBOOK_TEN="0", AIMEMORYBOOK_DIALOGUE="0", AIMEMORYBOOK_HALU="1")
        writer = create_client(FRAME)
        calls = add_user_sessions(user, frame=FRAME, version=VERSION, client=writer,
                                  added_sessions_path=Path(folder) / "marker", added_sessions=set())
        check(len(calls) == len(user["sessions"]), "incomplete ingestion")
        client = create_client(FRAME)
        owner = user_id_for(VERSION, str(user["uuid"]))
        responder = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=capture)))
        try:
            for index, meta in enumerate(iter_questions(user, VERSION), start=start):
                question = meta["question"]["question"]
                result = dispatch_search(FRAME, client, question, owner, 200)
                context, ms, direct, raw = unpack_search_result(result)
                check(not direct and raw.strip() and len(raw.encode()) <= 24600, "invalid retrieval")
                entry = build_search_entry(meta, context=context, duration_ms=ms, status=STATUS_SUCCESS)
                record = asyncio.run(process_qa(owner, entry, responder, MODEL, asyncio.Semaphore(1), FRAME, True))
                message, = record["model_input"]
                text = message["content"]
                check(record["answer"] == "pending" and text.count(raw) == 1 and question in text,
                      "unrecognized prompt")
                data = text.encode()
                with (out / "prompts" / f"{index:04d}.txt").open("xb") as f:
                    f.write(data)
                jobs.append(dict(index=index, group=group, key=sha256(data).hexdigest(), question=question,
                                 category=record["category"], difficulty=record["difficulty"],
                                 golden_answer=record["golden_answer"]))
        finally:
            client.delete(owner)
    return jobs


def prepare(source, out):
    check(not os.getenv("OPENAI_API_KEY") and not os.getenv("OPENROUTER_API_KEY"), "prepare offline")
    os.umask(0o077)
    out = out.resolve()
    out.mkdir()
    (out / "prompts").mkdir()
    template = dict(system=JUDGE_SYSTEM_PROMPT, user=HM_JUDGE_PROMPT)
    with mp.get_context("spawn").Pool(int(os.getenv("HALU_WORKERS", "3"))) as pool:
        return save(out, pool.imap(stage, [(out, *task) for task in work(source)]), template)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))

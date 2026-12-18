"""Offline capture of OmniMemEval's BEAM 100K reader inputs. No API calls."""

import asyncio
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import duckdb
from beam.beam_ingestion import ingest_conversation
from beam.beam_search import parse_probing_questions
from beam.beam_responses import process_question
from beam.beam_common import build_question_meta, build_search_entry, STATUS_SUCCESS
from client_factory import create_client
from utils.search_helpers import dispatch_search, unpack_search_result
from utils.prompts import BEAM_RUBRIC_ITEM_JUDGE_PROMPT, BEAM_EVENT_ORDERING_JUDGE_PROMPT

DATA = "c0519be25907005ba873c927c50877471d550873039d96c041554d0075a78ace"
CONTEXT = "6d72cb3d6b890ef4c02b27c93d587f8e34bab2fe8a5cd5195435021ab1959786"
MODEL = "gpt-6.2-sol"
FRAME = "aimemorybook"


def check(value, reason):
    if not value:
        raise ValueError(reason)


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


async def capture(*, model, messages, temperature):
    check(model == MODEL and temperature == 0, "answer model contract")
    check(len(messages) == 1 and messages[0]["role"] == "user", "unexpected answer input")
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="pending"))])


def stage(args):
    out, group, row = args
    os.environ.update(AIMEMORYBOOK_READER="0", AIMEMORYBOOK_PAIRED="0", AIMEMORYBOOK_DIALOGUE="0",
                      AIMEMORYBOOK_TEN="0", AIMEMORYBOOK_HALU="0", AIMEMORYBOOK_ARCHIVE="1")
    row["_scale"] = "100k"
    jobs, history = [], []
    with TemporaryDirectory() as store:
        os.environ["AIMEMORYBOOK_DIR"] = store
        with open(Path(store) / "progress", "w") as f, open(os.devnull, "w") as sink, redirect_stdout(sink):
            _, _, calls, failed = ingest_conversation(row, "frozen", FRAME, set(), f)
        check(not failed and len(calls) == len(row["chat"]), "incomplete ingestion")
        client = create_client(FRAME)
        fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=capture)))
        questions = build_question_meta(row, version="frozen", parse_probing_questions=parse_probing_questions)
        check(len(questions) == 20, "expected 20 questions per conversation")
        for offset, meta in enumerate(questions):
            index = group * 20 + offset
            question = meta["question"]["question"]
            result = dispatch_search(FRAME, client, question, meta["user_id"], 200)
            context, ms, direct, raw = unpack_search_result(result)
            check(not direct and raw.strip(), "missing memories or direct answer")
            entry = build_search_entry(meta, context=context, duration_ms=ms, status=STATUS_SUCCESS)
            response = asyncio.run(process_question(entry, fake, MODEL, asyncio.Semaphore(1), FRAME, True))
            message, = response["model_input"]
            text = message["content"]
            check(response["answer"] == "pending" and text.count(raw) == 1 and question in text,
                  "unexpected response transformation")
            check(response["rubric"] and isinstance(response["rubric"], list), "missing rubric")
            content = text.encode()
            check(len(content) <= 73000, "reader size")
            with (out / "prompts" / f"{index:04d}.txt").open("xb") as stream:
                stream.write(content)
            history.append(sha256(raw.encode()).digest())
            jobs.append(dict(index=index, key=sha256(content).hexdigest(), group=group,
                             category=response["dimension"], question=question, rubric=response["rubric"]))
    return jobs, history


def prepare(source, out):
    check(not (os.getenv("OPENAI_API_KEY") or os.getenv("OPENROUTER_API_KEY")), "prepare without credentials")
    os.umask(0o077)
    check(sha256(source.read_bytes()).hexdigest() == DATA, "source checksum")
    table = duckdb.read_parquet(str(source))
    tasks = [(out, i, dict(zip(table.columns, row))) for i, row in enumerate(table.fetchall())]
    check(len(tasks) == 20, "expected complete split")
    out.mkdir()
    (out / "prompts").mkdir()
    jobs = []
    contexts = sha256()
    with ProcessPoolExecutor(max_workers=3) as pool:
        for entries, history in pool.map(stage, tasks):
            jobs.extend(entries)
            for digest in history:
                contexts.update(digest)
    check(contexts.hexdigest() == CONTEXT, "retrieval drift")
    print("Retrieved histories SHA-256", contexts.hexdigest())
    template = dict(system="You are a precise and fair evaluation judge.",
                    user=BEAM_RUBRIC_ITEM_JUDGE_PROMPT, ordering=BEAM_EVENT_ORDERING_JUDGE_PROMPT)
    (out / "private_jobs.json").write_bytes(compact(jobs))
    (out / "template.json").write_bytes(compact(template))
    print("Reader calls", len(jobs), "judge calls",
          sum(1 if j["category"] == "event_ordering" else len(j["rubric"]) for j in jobs))
    print("Queue SHA-256", sha256(compact([jobs, template])).hexdigest())
    sizes = [p.stat().st_size for p in (out / "prompts").iterdir()]
    print("Reader UTF-8 bytes", sum(sizes), "max", max(sizes))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))

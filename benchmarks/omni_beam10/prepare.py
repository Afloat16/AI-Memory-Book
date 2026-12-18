"""Offline capture of OmniMemEval's BEAM 10M reader inputs. No API calls."""

import asyncio
from contextlib import redirect_stdout
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from benchmarks.omni_beam10.beam_data import conversations, dated_sessions
from beam.beam_ingestion import flatten_session, ingest_conversation
from beam.beam_search import parse_probing_questions
from beam.beam_responses import process_question
from beam.beam_common import build_question_meta, build_search_entry, STATUS_SUCCESS
from client_factory import create_client
from utils.search_helpers import dispatch_search, unpack_search_result
from utils.prompts import BEAM_RUBRIC_ITEM_JUDGE_PROMPT, BEAM_EVENT_ORDERING_JUDGE_PROMPT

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
    os.environ.update(AIMEMORYBOOK_READER="0", AIMEMORYBOOK_PAIRED="0", AIMEMORYBOOK_TEN="1", AIMEMORYBOOK_HALU="0", AIMEMORYBOOK_DIALOGUE="0")
    row["_scale"] = "10m"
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
            check(len(content) <= 106000, "reader size")
            with (out / "prompts" / f"{index:04d}.txt").open("xb") as stream:
                stream.write(content)
            history.append(sha256(raw.encode()).digest())
            jobs.append(dict(index=index, key=sha256(content).hexdigest(), group=group,
                             category=response["dimension"], question=question, rubric=response["rubric"]))
        client.delete(questions[0]["user_id"])
    return jobs, history


def prepare(source, out):
    check(not (os.getenv("OPENAI_API_KEY") or os.getenv("OPENROUTER_API_KEY")), "prepare without credentials")
    os.umask(0o077)
    out.mkdir()
    (out / "prompts").mkdir()
    jobs = []
    contexts = sha256()
    turn_count = group_count = 0
    for group, row in enumerate(conversations(source)):
        blocks = []
        for session in row["chat"]:
            turns = flatten_session(session)
            turn_count += len(turns)
            blocks.extend(dated_sessions(turns))
        row["chat"] = blocks
        group_count += len(blocks)
        entries, history = stage((out, group, row))
        jobs.extend(entries)
        for digest in history:
            contexts.update(digest)
        print("Prepared", len(jobs), flush=True)
    check(len(jobs) == 200 and turn_count == 208696, "incomplete split")
    print("Messages", turn_count, "dated groups", group_count)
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

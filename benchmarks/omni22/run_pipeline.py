"""Offline per-session OmniMemEval invocation. Keep OMNI_DIR private."""
import asyncio
from contextlib import chdir, redirect_stdout
from hashlib import file_digest, sha256
import json
import multiprocessing as mp
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from benchmarks.omni22 import reflect
from longmemeval import lme_responses as answers, lme_streaming as stream
from longmemeval.lme_common import get_single_search_entry, user_id_for
from utils.prompts import JUDGE_SYSTEM_PROMPT, JUDGE_PROMPT
from utils.streaming import delete_user_data

FRAME = "aimemorybook"
VERSION = "book22"
CHECKSUM = "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442"


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def check(ok, why):
    if not ok:
        raise ValueError(why)


def one(i):
    user = user_id_for(VERSION, i)
    with TemporaryDirectory() as folder, chdir(folder), open(os.devnull, "w") as quiet, redirect_stdout(quiet):
        os.environ["AIMEMORYBOOK_DIR"] = folder
        client = stream.create_client(FRAME)
        delete_user_data(FRAME, client, user)
        reflect.last_id = None
        try:
            stream.add_conversation(table, i, FRAME, VERSION, client, "per-session")
            packet = stream.search_conversation(table, i, FRAME, VERSION, 2000, allow_empty_search=False)
        finally:
            delete_user_data(FRAME, client, user)
        entry = get_single_search_entry(packet, user)
        check(entry and entry["status"] == "success" and entry.get("reflect_answer"), "missing reflection")
        check(reflect.last_id and re.fullmatch("[0-9a-f]{64}", reflect.last_id), "invalid key")
        answer = asyncio.run(answers.process_qa(
            user, entry, None, None, asyncio.Semaphore(1), frame=FRAME
        ))
        check(answer["status"] == "success" and answer["answer"] == entry["reflect_answer"], "answer changed")
        row = table.iloc[i]
        check(answer["question"] == row["question"] and answer["golden_answer"] == row["answer"],
              "question mismatch")
        check(answer["category"] == row["question_type"] and answer["question_date"] == row["question_date"],
              "metadata mismatch")
    return dict(key=reflect.last_id, question=answer["question"], golden_answer=answer["golden_answer"]), {
        "index": i, "id": row["question_id"], "category": answer["category"], "answer": answer["answer"]
    }


def main(stage):
    global table
    check(stage in ("prepare", "replay"), "use prepare or replay")
    data = Path(os.environ["LME_DATA"]).resolve(strict=True)
    with data.open("rb") as f:
        check(file_digest(f, "sha256").hexdigest() == CHECKSUM, "wrong data")
    out = Path(os.environ["OMNI_DIR"]).resolve()
    os.environ.update(OMNI_DIR=str(out), OMNI_STAGE=stage, AIMEMORYBOOK_READER="1")
    if stage == "prepare":
        out.mkdir(mode=0o700, parents=True, exist_ok=True)
        check(not any(out.iterdir()), "provide an empty output directory")
    else:
        check((out / "results.json").is_file(), "missing responses")
    table = stream.load_lme_dataframe(data)
    check(len(table) == table.question_id.nunique() == 500, "incomplete split")
    jobs, rows = [], []
    with mp.get_context("fork").Pool(int(os.environ.get("OMNI_WORKERS", "3"))) as workers:
        for job, row in workers.imap(one, range(500)):
            raw = (out / "prompts" / (job["key"] + ".json")).read_bytes()
            check(sha256(raw).hexdigest() == job["key"], "prompt checksum")
            check(json.loads(raw)["question"] == job["question"], "unordered prompt")
            jobs.append(job)
            rows.append(row)
            if len(jobs) % 50 == 0:
                print("completed", len(jobs), flush=True)
    check(len(set(j["key"] for j in jobs)) == 500, "duplicate key")
    check(len(list((out / "prompts").glob("*.json"))) == 500, "unexpected prompt count")
    template = dict(system=JUDGE_SYSTEM_PROMPT, user=JUDGE_PROMPT)
    for field, content in (("template", template), ("jobs", jobs)):
        path = out / (field + ".json")
        if stage == "prepare":
            path.write_text(compact(content) + "\n", encoding="utf8")
        check(json.loads(path.read_bytes()) == content, field + " changed")
    if stage == "replay":
        from grade_offline import grade
        grade(out, jobs, rows)
    else:
        check(all(r["answer"] == "pending" for r in rows), "unexpected answers")
        print("ordered prompt digest", sha256("".join(j["key"] for j in jobs).encode()).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1])

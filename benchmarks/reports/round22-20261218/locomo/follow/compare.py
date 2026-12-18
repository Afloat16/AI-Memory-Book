"""One offline retention audit. Use locally sealed prompts or recreate them first."""

from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys

from benchmarks.omni_locomo.audit import history, index_archive, visible
from benchmarks.omni_locomo.prepare import source, check
from benchmarks.public_memory import evidence_ids
from locomo.locomo_common import filter_eval_qas
from utils.prompts import LOCOMO_ANSWER_PROMPT
from utils.time import parse_locomo_time

from supplement import supplement

MANIFEST = "feea8f7db6d6fd0ede2e9da5cff877dbd22b256f3fca9b971ad2607903e4e753"


def archive_groups(dataset, queue, jobs):
    offset = 0
    for row in dataset:
        archive = row["conversation"]
        a, b = archive["speaker_a"], archive["speaker_b"]
        dates, turns = [], []
        for i in range(35):
            key = f"session_{i}"
            if archive.get(key) is None:
                continue
            stamps = parse_locomo_time(archive[key + "_date_time"])
            dates.append(stamps.strftime("%Y/%m/%d (%a) %H:%M"))
            session = []
            for m in archive[key]:
                if m["speaker"] not in (a, b):
                    continue
                text = m["speaker"] + ": " + m["text"]
                if m.get("blip_caption"):
                    text += " [image: " + m["blip_caption"] + "]"
                session.append(dict(role="user", content=text))
            turns.append(session)
        queries = [qa["question"] for qa in filter_eval_qas(row["qa"])]
        yield (queue, offset, jobs[offset:offset + len(queries)], turns, dates, queries)
        offset += len(queries)


def extract(queue, index, job, query):
    raw = (queue / "prompts" / f"{index:04d}.txt").read_bytes()
    check(sha256(raw).hexdigest() == job["key"], "prompt digest")
    content = raw.decode()
    before, after = LOCOMO_ANSWER_PROMPT.format(context="%%%HISTORY%%%", question=query).split("%%%HISTORY%%%")
    check(content.startswith(before) and content.endswith(after), "prompt template")
    lead, body = content[len(before):-len(after)].split("\n\n", 1)
    check(sha256(body.encode()).hexdigest() == job["history_sha256"], "history digest")
    return before + lead + "\n\n", body, after


def generate(task):
    queue, offset, jobs, turns, dates, queries = task
    result = []
    for i, (job, query) in enumerate(zip(jobs, queries, strict=True), offset):
        prefix, old, tail = extract(queue, i, job, query)
        new = supplement(query, turns, dates, old).strip()
        check(new.startswith(old), "original history changed")
        extra = new[len(old):]
        check(len(extra.encode()) <= 5000, "supplement size")
        digest = sha256((prefix + new + tail).encode()).hexdigest()
        result.append((digest, extra))
    return result


def compare(path, queue):
    raw = (queue / "jobs.json").read_bytes()
    check(sha256(raw).hexdigest() == MANIFEST, "original manifest mismatch")
    jobs = json.loads(raw)
    tasks = list(archive_groups(source(path), queue, jobs))
    with ProcessPoolExecutor(max_workers=4) as pool:
        sealed = [row for group in pool.map(generate, tasks) for row in group]
    check(len(sealed) == len(jobs) == 1540, "incomplete queue")
    digest = sha256("".join(h for h, _ in sealed).encode()).hexdigest()
    print("sealed", digest, file=sys.stderr, flush=True)

    # Scoring-only fields are accessed here, after every expansion is frozen.
    counts = defaultdict(Counter)
    index = 0
    for row in source(path):
        units = index_archive(row["conversation"])
        for qa in filter_eval_qas(row["qa"]):
            prefix, old, tail = extract(queue, index, jobs[index], qa["question"])
            prompt_hash, extra = sealed[index]
            check(sha256((prefix + old + extra + tail).encode()).hexdigest() == prompt_hash,
                  "expansion mismatch")
            references = evidence_ids(qa.get("evidence", []))
            hits = []
            for body in (old, old + extra):
                job = dict(history_sha256=sha256(body.encode()).hexdigest())
                dated = history(prefix + body + tail, qa["question"], job)
                hits.append({ref for ref in references if ref in units and visible(units[ref], dated)})
            before, after = hits
            for key in ("all", str(qa["category"])):
                bucket = counts[key]
                bucket["items"] += 1
                bucket["refs"] += len(references)
                bucket["lost_refs"] += len(before - after)
                for label, retained in (("before", before), ("after", after)):
                    bucket[label + "_refs"] += len(retained)
                    bucket[label + "_full"] += int(bool(retained) and len(retained) == len(references))
                    bucket[label + "_any"] += int(bool(retained))
            index += 1
    sizes = [len(extra.encode()) for _, extra in sealed]
    return dict(coverage=counts, history_prefix_preserved=len(sealed), input_sha256=MANIFEST,
                output_prompt_digests_sha256=digest, max_added_bytes=max(sizes),
                total_added_bytes=sum(sizes), changed=sum(bool(n) for n in sizes))


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, sort_keys=True))

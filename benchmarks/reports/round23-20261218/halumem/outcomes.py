"""Post-freeze source audit, separate from retrieval and answer generation.

Only counts appear in this report. A session hit means the text includes
at least one user statement from each annotated source session. It does not
establish retention of every supporting fact.
"""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from benchmarks.omni_halu.fetch import FILE, DIGEST, compact
from benchmarks.omni_halu.regenerate import BOUND, normalize, templates


def require(value, reason):
    if not value:
        raise ValueError(reason)


def validate_history(history, dates, sessions, count):
    """Verify exact text, role, order, timestamp and multiplicity."""
    matched = set()
    previous = ""
    covered = set()
    for line in history.split("\n"):
        day, *pairs = json.loads(line)
        sid = dates.index(day)
        require(sid not in matched and previous <= day and pairs, "date mismatch")
        previous = day
        matched.add(sid)
        src = iter(sessions[sid])
        for role, body in pairs:
            expected = {"role": {"U": "user", "A": "assistant"}[role], "content": body}
            require(any(entry == expected for entry in src), "source mismatch")
            count["turns"] += 1
            if role == "U":
                count["user_turns"] += 1
                covered.add(sid)
    return covered


def score(source, folder, upstream, rows):
    # Bind the full queue without displaying questions or any answers.
    jobs = json.loads((folder / "private_jobs.json").read_bytes())
    judge = json.loads((folder / "template.json").read_bytes())
    require(sha256(compact([jobs, judge])).hexdigest() == BOUND, "unknown queue")
    raw = (source / FILE).read_bytes()
    require(sha256(raw).hexdigest() == DIGEST, "unexpected source")
    prompts = templates(upstream)
    marker = "{memories}"
    count, buckets = Counter(), defaultdict(Counter)
    byte_counts = []
    for row in raw.splitlines():
        user = json.loads(
            row, object_pairs_hook=lambda x: {k: v for k, v in x if k not in ("answer", "persona_info")}
        )
        sessions = user["sessions"]
        records, dates = normalize(sessions)
        require(len(dates) == len(set(dates)), "expected distinct dates within this archive")
        mapping = defaultdict(set)
        for sid, s in enumerate(sessions):
            for p in s["memory_points"]:
                mapping[p["memory_type"], p["memory_content"]].add(sid)
        for s in sessions:
            for item in s.get("questions", []):
                i = count["questions"]
                msg = (folder / "prompts" / f"{i:04d}.txt").read_bytes()
                require(sha256(msg).hexdigest() == jobs[i]["key"], "prompt mismatch")
                template = prompts["HM_ANSWER_PROMPT"].format(
                    context=prompts["CONTEXT_TEMPLATE"], question=item["question"]
                )
                prefix, suffix = template.split(marker)
                text = msg.decode()
                require(text.startswith(prefix) and text.endswith(suffix), "template mismatch")
                history = text[len(prefix) : -len(suffix)]
                size = len(history.encode())
                require(0 < size <= 24600, "history budget")
                byte_counts.append(size)
                covered = validate_history(history, dates, records, count)
                count["questions"] += 1
                result = rows[i]
                require(result["index"] == i and result["key"] == jobs[i]["key"] and
                        result["category"] == item["question_type"], "different evaluation")
                missed = int(not result["correct"])
                count["wrong"] += missed
                labels = item.get("evidence", [])
                if not labels:
                    count["unmarked"] += 1
                    count["wrong_unmarked"] += missed
                    continue
                sources = [mapping[e["memory_type"], e["memory_content"]] for e in labels]
                if not all(sources):
                    count["unmapped"] += 1
                    count["wrong_unmapped"] += missed
                    continue
                if any(len(group) > 1 for group in sources):
                    count["ambiguous"] += 1
                    count["wrong_ambiguous"] += missed
                    continue
                target = set().union(*sources)
                for key in ("all", item["question_type"]):
                    bucket = buckets[key]
                    bucket["eligible"] += 1
                    bucket["hit"] += int(target <= covered)
                    bucket["wrong_hit" if target <= covered else "wrong_miss"] += missed
    require(
        count["questions"] == len(jobs) == 3467 and buckets["all"]["eligible"] == 2596, "incomplete coverage"
    )
    return dict(
        queue=BOUND,
        counts=count,
        source_sessions=buckets,
        history_bytes=dict(maximum=max(byte_counts), total=sum(byte_counts)),
    )
if __name__ == "__main__":
    inputs = list(map(Path, sys.argv[1:]))
    if len(inputs) != 4:
        raise ValueError("expected input directory, queue directory, upstream prompts.py, audit.json")
    audit = json.loads(inputs[-1].read_bytes())
    require(audit["queue_sha256"] == BOUND and len(audit["records"]) == 3467, "audit")
    output = score(*inputs[:3], audit["records"])
    print(json.dumps(output, indent=2, sort_keys=True))


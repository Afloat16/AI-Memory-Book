"""Compare frozen source visibility using the two input archives only."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from benchmarks.omni_locomo.audit import history, index_archive, visible
from benchmarks.omni_locomo.prepare import check, compact, source
from benchmarks.omni_locomo.regenerate import BOUND
from benchmarks.public_memory import evidence_ids
from locomo.locomo_common import filter_eval_qas
from utils.prompts import LOCOMO_ANSWER_PROMPT

PREVIOUS = "4a4b417031094a761b5181656bae6af18bd4acfc65b37dc2608d09dfc855f1d0"


def read_queue(path, expected):
    ordered = json.loads((path / "private_jobs.json").read_bytes())
    template = json.loads((path / "template.json").read_bytes())
    check(sha256(compact([ordered, template])).hexdigest() == expected, "manifest mismatch")
    return ordered


def read_history(path, idx, job, query):
    content = (path / "prompts" / f"{idx:04d}.txt").read_bytes()
    check(idx == job["index"] and query == job["question"] and
          sha256(content).hexdigest() == job["key"], "question or message mismatch")
    template = LOCOMO_ANSWER_PROMPT.format(context="%%%HISTORY%%%", question=query)
    before, after = template.split("%%%HISTORY%%%")
    body = content.decode()[len(before):-len(after)].split("\n\n", 1)[1]
    return history(content.decode(), query, {"history_sha256": sha256(body.encode()).hexdigest()})


def paired(dataset, prior, current):
    old, new = read_queue(prior, PREVIOUS), read_queue(current, BOUND)
    check(len(old) == len(new) == 1540, "coverage")
    counts = defaultdict(Counter)
    index = 0
    for row in source(dataset):
        units = index_archive(row["conversation"])
        for qa in filter_eval_qas(row["qa"]):
            refs = evidence_ids(qa.get("evidence", []))
            hits = []
            for path, jobs in ((prior, old), (current, new)):
                dated = read_history(path, index, jobs[index], qa["question"])
                hits.append({ref for ref in refs if ref in units and visible(units[ref], dated)})
            previous, proposed = hits
            for scope in ("all", str(qa["category"])):
                c = counts[scope]
                c["items"] += 1
                c["sources"] += len(refs)
                c["gained_sources"] += len(proposed - previous)
                c["lost_sources"] += len(previous - proposed)
                was, now = (bool(x) and len(x) == len(refs) for x in hits)
                c["gained_complete"] += int(now and not was)
                c["lost_complete"] += int(was and not now)
                for name, subset in (("previous", previous), ("proposed", proposed)):
                    c[name + "_complete"] += int(bool(subset) and len(subset) == len(refs))
                    c[name + "_any"] += int(bool(subset))
                    c[name + "_retained"] += len(subset)
            index += 1
    check(index == len(new), "input order")
    return {"previous": PREVIOUS, "proposed": BOUND, "coverage": counts}


if __name__ == "__main__":
    print(json.dumps(paired(*(Path(arg) for arg in sys.argv[1:])), indent=2, sort_keys=True))

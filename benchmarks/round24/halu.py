"""HaluMem-Medium (IAAR-Shanghai, CC BY-NC-ND 4.0). Keep all input text local."""
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys

from benchmarks.round24.dated import DatedIndex


def evaluate(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != "486fbc130a5c8781a2af27ffa508a1d7855245137aa449c193ac4d29c45634e7":
        raise ValueError("wrong HaluMem-Medium release")
    counts, buckets = Counter(), defaultdict(Counter)
    for n, line in enumerate(raw.splitlines(), 1):
        sessions = json.loads(line)["sessions"]
        dates, records, sources = [], [], defaultdict(set)
        for sid, session in enumerate(sessions):
            date = session.get("end_time", session.get("start_time", ""))
            stamp = datetime.strptime(date.strip(), "%b %d, %Y, %H:%M:%S")
            dates.append(stamp.strftime("%Y/%m/%d (%a) %H:%M"))
            records.append([dict(role=m["role"], content=m["content"]) for m in session["dialogue"]])
            for p in session["memory_points"]:
                sources[p["memory_type"], p["memory_content"]].add(sid)
        if len(set(dates)) != len(dates):
            raise ValueError("ambiguous dates")
        index = DatedIndex(records, dates)
        for session in sessions:
            for item in session.get("questions", []):
                counts["questions"] += 1
                result = index.search(item["question"])
                size = len("\n".join(result).encode())
                if size > 24600 or len(result) > 200:
                    raise ValueError("budget exceeded")
                counts["bytes"] += size
                counts["empty"] += not result
                covered = set()
                for block in result:
                    day, *turns = json.loads(block)
                    sid = dates.index(day)
                    original = iter(records[sid])
                    for code, text in turns:
                        target = {"role": {"U": "user", "A": "assistant"}[code], "content": text}
                        if not any(t == target for t in original):
                            raise ValueError("source mismatch")
                        if code == "U":
                            counts["user_turns"] += 1
                            covered.add(sid)
                labels = [sources[e["memory_type"], e["memory_content"]] for e in item.get("evidence", [])]
                if not labels or any(len(ids) != 1 for ids in labels):
                    counts["ineligible"] += 1
                    continue
                wanted = set.union(*labels)
                for key in ("all", item["question_type"]):
                    buckets[key]["eligible"] += 1
                    buckets[key]["hit"] += int(wanted <= covered)
        print("processed", n, counts["questions"], file=sys.stderr, flush=True)
    if counts["questions"] != 3467 or buckets["all"]["eligible"] != 2596:
        raise ValueError("wrong denominator")
    return dict(counts=counts, source_sessions=buckets)


if __name__ == "__main__":
    print(json.dumps(evaluate(Path(sys.argv[1])), sort_keys=True, indent=2))

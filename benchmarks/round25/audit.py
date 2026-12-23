"""Evaluate a finished retrieval stream. Evidence annotations are used only here."""
from collections import Counter, defaultdict
import json

from benchmarks.session_retrieval import timestamp

from benchmarks.omni_halu.continuation import words
from .inputs import clean


def ids(obj):
    if type(obj) is int:
        yield obj
    elif isinstance(obj, (list, dict)):
        for v in obj.values() if isinstance(obj, dict) else obj:
            yield from ids(v)
    else:
        raise ValueError("invalid source ID")


def decode(text, dates, sessions, previous):
    actual = set()
    lines = text.split("\n")
    if not 1 <= len(lines) <= 200:
        raise ValueError("wrong context count")
    seen = set()
    ordered_dates = [timestamp(d, i) for i, d in enumerate(dates)]
    last_date = None
    for line in lines:
        data = json.loads(line)
        if isinstance(data, dict):
            day, turns = data["date"], data["turns"]
        else:
            day, *turns = data
        sid = dates.index(day)
        if sid in seen or not turns or (last_date is not None and ordered_dates[sid] < last_date):
            raise ValueError("repeated, empty or out-of-order block")
        last_date = ordered_dates[sid]
        seen.add(sid)
        previous_pos = -1
        for turn in turns:
            if previous == "halu":
                code, value = turn
                role = {"U": "user", "A": "assistant"}[code]
                target = dict(role=role, content=value)
                pos = sessions[sid].index(target, previous_pos + 1)
            else:
                number, code, value = turn
                pos = number - 1
                if pos <= previous_pos or not 0 <= pos < len(sessions[sid]):
                    raise ValueError("position mismatch")
                if previous == "beam" and code == "assistant_excerpt":
                    original = sessions[sid][pos]
                    if original["role"] != "assistant" or value.strip("…") not in original["content"]:
                        raise ValueError("invalid excerpt")
                    previous_pos = pos
                    continue
                role = code if previous == "beam" else {"U": "user", "A": "assistant"}[code]
                if sessions[sid][pos] != dict(role=role, content=value):
                    raise ValueError("text or speaker differs from source")
            if not previous and role == "assistant":
                parent = next((j for j in range(pos - 1, -1, -1)
                               if sessions[sid][j]["role"] == "user"
                               and sessions[sid][j]["content"].strip()), None)
                if parent is None or (sid, parent) not in actual:
                    raise ValueError("reply without matching prompt")
            actual.add((sid, pos))
            previous_pos = pos
    return actual


def assess(track, group, streams, *, previous=False):
    sessions, dates, _ = clean(track, group)
    if len(dates) != len(set(dates)):
        raise ValueError("ambiguous date")
    history, labeled = group
    if track == "beam":
        lookup = {m["id"]: (s, p) for s, row in enumerate(history) for p, m in enumerate(row)}
        if len(lookup) != sum(map(len, history)):
            raise ValueError("duplicate source")
    else:
        sources, users, lexical = defaultdict(set), defaultdict(set), {}
        for sid, session in enumerate(history):
            for point in session["memory_points"]:
                sources[point["memory_type"], point["memory_content"]].add(sid)
            for p, item in enumerate(sessions[sid]):
                if item["role"] == "user":
                    users[sid].add((sid, p))
                    lexical[sid, p] = words(item["content"])
        voc = {s: set().union(*(lexical[k] for k in keys)) for s, keys in users.items()}
        df = Counter(t for terms in voc.values() for t in terms)
    for (category, item), text in zip(labeled, streams, strict=True):
        selected = decode(text, dates, sessions, track if previous else None)
        metrics = Counter(queries=1, history_bytes=len(text.encode()), intact_turns=len(selected))
        if track == "beam":
            required = {lookup[i] for i in ids(item.get("source_chat_ids", []))}
            if required:
                have = required & selected
                metrics.update(eligible=1, all=int(required <= selected), any=int(bool(have)),
                               source_hits=len(have), sources=len(required))
                for role in ("user", "assistant"):
                    subset = {k for k in required if sessions[k[0]][k[1]]["role"] == role}
                    metrics[role + "_targets"] += len(subset)
                    metrics[role + "_hits"] += len(subset & selected)
        else:
            labels = item.get("evidence", [])
            mapped = [sources[e["memory_type"], e["memory_content"]] for e in labels]
            if mapped and all(len(v) == 1 for v in mapped):
                wanted = set.union(*mapped)
                metrics.update(eligible=1, all=int(all(users[s] & selected for s in wanted)),
                               full_user_sessions=int(all(users[s] <= selected for s in wanted)))
                # An additional lexical diagnostic. Select distinct source-session terms
                # that appear in the evidence description but are absent from the query.
                query = words(item["question"])
                required = {(s, w) for e, group_ids in zip(labels, mapped, strict=True) for s in group_ids
                            for w in (words(e["memory_content"]) - query) & voc[s] if df[w] <= len(dates) / 5}
                if required:
                    visible = {(s, w) for s in wanted for k in users[s] & selected for w in lexical[k]}
                    metrics.update(detail_eligible=1, details=len(required), detail_hits=len(required & visible),
                                   all_details=int(required <= visible))
        yield category, metrics

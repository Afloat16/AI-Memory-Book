"""Checksum-bound local inputs. No credentials, remote imports or inference."""
import ast
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path

BEAM = "c0519be25907005ba873c927c50877471d550873039d96c041554d0075a78ace"
HALU = "486fbc130a5c8781a2af27ffa508a1d7855245137aa449c193ac4d29c45634e7"
PROMPTS = "0e0eadc6a476a89f8d5f8b60e37a0139585b998e228152e66a95109bedb71bbe"


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(raw):
    return sha256(raw if isinstance(raw, bytes) else raw.encode()).hexdigest()


def checked(path, checksum):
    content = Path(path).read_bytes()
    if digest(content) != checksum:
        raise ValueError("unexpected public input")
    return content


def templates(path):
    names = {"CONTEXT_TEMPLATE", "BEAM_ANSWER_PROMPT", "BEAM_RUBRIC_ITEM_JUDGE_PROMPT",
             "BEAM_EVENT_ORDERING_JUDGE_PROMPT", "HM_ANSWER_PROMPT",
             "JUDGE_SYSTEM_PROMPT", "HM_JUDGE_PROMPT"}
    found = {}
    for node in ast.parse(checked(path, PROMPTS)).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in names:
                found[name] = ast.literal_eval(node.value)
    if found.keys() != names:
        raise ValueError("missing templates")
    return found


def read(track, path):
    if track == "beam":
        import duckdb
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "source.parquet"
            file.write_bytes(checked(path, BEAM))
            rows = duckdb.read_parquet(str(file)).project("chat, probing_questions").fetchall()
        data = [(chat, [(key, q) for key, group in ast.literal_eval(raw).items() for q in group])
                for chat, raw in rows]
    elif track == "halu":
        users = [json.loads(s) for s in checked(path, HALU).splitlines()]
        data = [(u["sessions"], [(q["question_type"], q) for s in u["sessions"]
                                 for q in s.get("questions", [])]) for u in users]
    else:
        raise ValueError("invalid track")
    if len(data) != 20 or sum(len(q) for _, q in data) != (400 if track == "beam" else 3467):
        raise ValueError("wrong split")
    return data


def clean(track, group):
    """Copy only dated dialogue, roles and questions across the search boundary."""
    history, questions = group
    sessions, dates = [], []
    for s in history:
        if track == "beam":
            stamp = datetime.strptime(s[0]["time_anchor"], "%B-%d-%Y")
            turns = s
        else:
            stamp = datetime.strptime(s.get("end_time", s.get("start_time", "")).strip(),
                                      "%b %d, %Y, %H:%M:%S")
            turns = s["dialogue"]
        dates.append(stamp.strftime("%Y/%m/%d (%a) %H:%M"))
        sessions.append([dict(role=t["role"], content=t["content"]) for t in turns])
    return sessions, dates, [q["question"] for _, q in questions]

"""HaluMem-Medium by IAAR-Shanghai. CC BY-NC-ND 4.0. Keep data local."""
import json
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

FILE = "HaluMem-Medium.jsonl"
REV = "cb04336aa1b732d4b24f5186c552456b4099806e"
URL = f"https://huggingface.co/datasets/IAAR-Shanghai/HaluMem/resolve/{REV}/{FILE}"
DIGEST = "486fbc130a5c8781a2af27ffa508a1d7855245137aa449c193ac4d29c45634e7"


def corpus(source):
    path = Path(source) / FILE
    if path.exists():
        raw = path.read_bytes()
    else:
        with urlopen(URL, timeout=150) as response:
            raw = response.read(35000000)
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("unexpected source")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
    users = list(map(json.loads, raw.splitlines()))
    if len(users) != 20 or len({row["uuid"] for row in users}) != 20:
        raise ValueError("incomplete split")
    return users


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def save(out, batches, template):
    jobs = []
    for group, batch in enumerate(batches):
        for row in batch:
            if row["group"] != group or row["index"] != len(jobs):
                raise ValueError("wrong order")
            jobs.append(row)
        print("Completed", len(jobs), flush=True)
    if len(jobs) != 3467:
        raise ValueError("incomplete queue")
    (out / "template.json").write_bytes(compact(template))
    (out / "private_jobs.json").write_bytes(compact(jobs))
    digest = sha256(compact([jobs, template])).hexdigest()
    print("SHA-256", digest, flush=True)
    return digest


def work(source):
    position = 0
    for i, user in enumerate(corpus(source)):
        yield position, i, user
        position += sum(len(s.get("questions", [])) for s in user["sessions"])

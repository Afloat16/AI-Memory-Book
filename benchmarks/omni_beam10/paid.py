"""One pass over a checksum-bound OmniMemEval queue. Isolated stdlib process."""
import collections
import concurrent.futures as cf
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import threading

HERE = Path(__file__).resolve().parent
MODEL = "gpt-6-luna"
JUDGE = "gpt-4o-mini-2024-07-18"
CAP = {"reader": 530000, "judge": 140000}  # integer microdollars
METER = {stage: collections.Counter() for stage in CAP}
LOCK = threading.Lock()
HALT = threading.Event()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def load():
    root = Path("wide")
    rows = json.loads((root / "private_jobs.json").read_bytes())
    template = json.loads((root / "template.json").read_bytes())
    if len(rows) != 200 or len({row["key"] for row in rows}) != 200:
        raise ValueError("unexpected queue shape")
    digest = sha(compact([rows, template]))
    if digest != "bcb4c1795ff5c1266b39ee37f7b5836a95739ed56b5e3ecf92124fbe68621e03":
        raise ValueError("upstream mismatch")
    inputs = []
    for i, row in enumerate(rows):
        raw = (root / "prompts" / f"{i:04d}.txt").read_bytes()
        if sha(raw) != row["key"] or len(raw) > 39000 or row["index"] != i:
            raise ValueError("invalid reader input")
        inputs.append(raw.decode())
    return rows, template, inputs


def reader(text,limit=12288):
    return dict(model=MODEL, store=False, service_tier="default",
                input=text, reasoning={"effort": "high"}, max_output_tokens=limit)


def judge(job, template, text):
    def request(user, limit):
        return dict(model=JUDGE, temperature=0, max_tokens=limit, messages=[
            dict(role="system", content=template["system"]), dict(role="user", content=user)])

    args = dict(question=job["question"], response=text)
    if job["category"] == "event_ordering":
        ref = "\n".join(f"{i+1}. {item}" for i, item in enumerate(job["rubric"]))
        return [request(template["ordering"].format(**args, reference_ordering=ref), 1536)]
    return [request(template["user"].format(**args, rubric_item=item), 512)
            for item in job["rubric"]]


def query(req):
    reading = req["model"] == MODEL
    stage = "reader" if reading else "judge"
    path = "/v1/responses" if reading else "/v1/chat/completions"
    raw = compact(req)
    meter = METER[stage]
    if len(raw) > (96000 if reading else 104000) or req["model"] not in (MODEL, JUDGE):
        raise ValueError("bad request")
    maximum = req["max_output_tokens" if reading else "max_tokens"]

    def price(a, b):
        return (a + 5*b + 9)//10 if reading else (15*a + 60*b + 99)//100

    upper = price(len(raw) + 2048, maximum)
    for attempt in range(9):
        if attempt and HALT.wait(min(60, 2**attempt)):
            break
        with LOCK:
            if HALT.is_set() or meter["bound"] + upper > CAP[stage]:
                HALT.set()
                raise RuntimeError("stop before ceiling")
            meter.update(attempts=1, bound=upper)
        conn = http.client.HTTPSConnection("api.openai.com", timeout=180)
        try:
            conn.request("POST", path, raw, {"Content-Type": "application/json",
                         "Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]})
            response = conn.getresponse()
            status, body = response.status, response.read(2000000)
        except (OSError, http.client.HTTPException):
            continue  # Uncertain charges keep the full reservation.
        finally:
            conn.close()
        if status == 429:
            with LOCK:
                meter.update(bound=-upper, throttled=1)
            continue
        if status >= 500:
            continue
        if status != 200:
            raise RuntimeError("HTTP status %d" % status)
        result = json.loads(body)
        usage = result["usage"]
        a = usage["input_tokens" if reading else "prompt_tokens"]
        b = usage["output_tokens" if reading else "completion_tokens"]
        if not (0 <= a <= len(raw)+2048 and 0 <= b <= maximum):
            raise ValueError("token envelope")
        if reading:
            text = "".join(t["text"] for x in result["output"] for t in x.get("content", [])
                           if t["type"] == "output_text")
        else:
            text = result["choices"][0]["message"]["content"]
        with LOCK:
            meter.update(bound=price(a, b)-upper, responses=1, input=a, output=b)
            if meter["responses"] % 50 == 0:
                print(stage, dict(meter), flush=True)
        # Let the upstream scorer decide how to handle malformed judgments.
        if reading and (not isinstance(text, str) or not text.strip()):
            raise ValueError("empty answer")
        text = text or ""
        return text, a, b, result["model"], sha(raw)
    raise RuntimeError("transport retry limit")


def run():
    jobs, template, inputs = load()
    saved = Path("initial.json")
    if saved.is_file():
        if sha(saved.read_bytes()) != "ba413967649c6dfb16f007823d2c5f319a3d718f2eb35ddc24ea9ae3fffc8610":
            raise ValueError("incorrect initial response digest")
        out = json.loads(saved.read_bytes())
        if len(out) != 200 or sum("answer" in r for r in out) != 18:
            raise ValueError("incomplete initial transport")
        for i, (r, item) in enumerate(zip(out, jobs, strict=True)):
            if r["index"] != i or r["key"] != item["key"] or "verdict" in r:
                raise ValueError("invalid recovery order")
            if "answer" in r and r["request"] != sha(compact(reader(inputs[i], 2600))):
                raise ValueError("invalid prior reader request")
    else:
        if os.getenv("GITHUB_ACTIONS"):
            raise ValueError("no recovery file")
        out = [dict(index=j["index"], key=j["key"]) for j in jobs]

    def read(i):
        if "answer" in out[i]:
            return
        text, a, b, model, digest = query(reader(inputs[i]))
        out[i].update(answer=text, input=a, output=b, reader=model, request=digest)

    def grade(i):
        items = [query(req) for req in judge(jobs[i], template, out[i]["answer"])]
        if not items or {r[3] for r in items} != {JUDGE}:
            raise ValueError("judge version")
        out[i].update(verdict=[r[0] for r in items], judge_input=sum(r[1] for r in items),
                      judge_output=sum(r[2] for r in items), judge=JUDGE,
                      judge_request=[r[4] for r in items])

    try:
        for function in (read, grade):
            with cf.ThreadPoolExecutor(max_workers=12) as pool:
                for task in cf.as_completed([pool.submit(function, i) for i in range(len(out))]):
                    if task.exception():
                        HALT.set()
                        task.result()
            print("stage digest", function.__name__, sha(compact(out)), flush=True)
    finally:
        print("reserved or spent", METER, flush=True)
        Path("usage.json").write_bytes(compact(METER))
        subprocess.run(["openssl", "cms", "-encrypt", "-binary", "-aes-256-cbc", "-outform", "DER",
                        "-out", "results.cms", str(HERE / "receipt.crt")], input=compact(out), check=True)


if __name__ == "__main__":
    run()

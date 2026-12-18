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
CAP = {"reader": 1840000, "judge": 410000}  # integer microdollars
METER = {stage: collections.Counter() for stage in CAP}
LOCK = threading.Lock()
HALT = threading.Event()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def load():
    root = Path("halu")
    rows = json.loads((root / "private_jobs.json").read_bytes())
    template = json.loads((root / "template.json").read_bytes())
    if len(rows) != 3467 or len({row["key"] for row in rows}) != 3189:
        raise ValueError("unexpected queue shape")
    digest = sha(compact([rows, template]))
    if digest != "045a71b906f7115f1fcf01c569560c23c8427746ea296ae8e69f67fb904ad3d1":
        raise ValueError("upstream mismatch")
    inputs = []
    for i, row in enumerate(rows):
        raw = (root / "prompts" / f"{i:04d}.txt").read_bytes()
        if sha(raw) != row["key"] or len(raw) > 16000 or row["index"] != i:
            raise ValueError("invalid reader input")
        inputs.append(raw.decode())
    return rows, template, inputs


def reader(text):
    return dict(model=MODEL, store=False, service_tier="default",
                input=text, reasoning={"effort": "medium"}, max_output_tokens=8192)


def judge(job, template, text):
    prompt = template["user"].format(question=job["question"], golden_answer=job["golden_answer"],
                                     response=text)
    return dict(model=JUDGE, temperature=0, max_tokens=512, messages=[
        dict(role="system", content=template["system"]), dict(role="user", content=prompt)])


def query(req):
    reading = req["model"] == MODEL
    stage = "reader" if reading else "judge"
    path = "/v1/responses" if reading else "/v1/chat/completions"
    raw = compact(req)
    meter = METER[stage]
    if len(raw) > (96000 if reading else 52000) or req["model"] not in (MODEL, JUDGE):
        raise ValueError("bad request")
    maximum = req["max_output_tokens" if reading else "max_tokens"]

    def price(a, b):
        return (a + 5*b + 9)//10 if reading else (15*a + 60*b + 99)//100

    upper = price(len(raw) + 2048, maximum)
    for attempt in range(12):
        if attempt and HALT.wait(min(60, 2**attempt)):
            break
        with LOCK:
            if HALT.is_set() or meter["bound"] + upper > CAP[stage]:
                HALT.set()
                raise RuntimeError("stop before ceiling")
            meter.update(attempts=1, bound=upper)
        conn = http.client.HTTPSConnection("api.openai.com", timeout=150)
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
    out = [dict(index=j["index"], key=j["key"]) for j in jobs]

    def read(i):
        text, a, b, model, digest = query(reader(inputs[i]))
        out[i].update(answer=text, input=a, output=b, reader=model, request=digest)

    def grade(i):
        reply, a, b, model, digest = query(judge(jobs[i], template, out[i]["answer"]))
        if model != JUDGE:
            raise ValueError("judge version")
        out[i].update(verdict=reply, judge_input=a, judge_output=b, judge=JUDGE, judge_request=digest)

    try:
        for function in (read, grade):
            with cf.ThreadPoolExecutor(max_workers=24) as pool:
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

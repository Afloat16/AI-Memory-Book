"""Recover missing adjudications without regenerating answers. Save every result."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import time

HERE = Path(__file__).resolve().parent
DIGEST = "60628c399785a14d27f5f15655791503a5dd9ff1b768332c09b6c702d4c1f06e"
MODEL = "gpt-4o-mini-2024-07-18"
PRIOR = 120294
CAP = 400000
meter = dict(bound=PRIOR, attempts=0, responses=0, input=0, output=0, throttled=0)


def compact(item):
    return json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def ask(req):
    raw = compact(req)
    if len(raw) > 112000 or req['model'] != MODEL or req['temperature'] or req['max_tokens'] not in (512, 1536):
        raise ValueError('unexpected request')
    def fee(a, b):
        return (a * 15 + b * 60 + 99) // 100
    upper = fee(len(raw) + 2048, req['max_tokens'])
    for attempt in range(24):
        if meter['bound'] + upper > CAP:
            raise RuntimeError('reservation limit')
        meter['attempts'] += 1
        meter['bound'] += upper
        c = http.client.HTTPSConnection('api.openai.com', timeout=120)
        try:
            c.request('POST', '/v1/chat/completions', raw, {'Content-Type': 'application/json',
                      'Authorization': 'Bearer ' + os.environ['OPENAI_API_KEY']})
            response = c.getresponse()
            status, body = response.status, response.read(2000000)
            pause = response.getheader('Retry-After', '')
        except (OSError, http.client.HTTPException):
            time.sleep(10)
            continue
        finally:
            c.close()
        if status == 429:
            meter["bound"] -= upper
            meter["throttled"] += 1
            err = json.loads(body).get('error', {})
            msg = str(err.get('message', '')).lower()
            typ = next((s for s in ('requests per day', 'requests per min', 'tokens per min',
                        'tokens per day', 'quota', 'billing', 'rpd', 'tpd', 'tpm', 'rpm') if s in msg), 'other')
            quota = err.get('code') in ('insufficient_quota', 'billing_hard_limit_reached')
            print("limit", typ, "quota", quota, "completed", meter["responses"], flush=True)
            if quota:
                raise RuntimeError("insufficient quota")
            wait = float(pause) if re.fullmatch(r'\d+(\.\d+)?', pause) else min(75, 5*2**attempt)
            if wait > 2700:
                raise RuntimeError("long reset interval")
            time.sleep(max(5, wait + 1))
            continue
        if status >= 500:
            time.sleep(10)
            continue
        if status != 200:
            raise RuntimeError('HTTP status %d' % status)
        result = json.loads(body)
        a = result["usage"]["prompt_tokens"]
        b = result["usage"]["completion_tokens"]
        if not (0 <= a <= len(raw) + 2048 and 0 <= b <= req["max_tokens"] and result['model'] == MODEL):
            raise ValueError("usage or model")
        meter["bound"] += fee(a,b) - upper
        meter["input"] += a
        meter["output"] += b
        meter["responses"] += 1
        return [result["choices"][0]["message"]["content"] or "", a, b, sha(raw)]
    raise RuntimeError("rate limit")


def run():
    incoming = Path("initial.json").read_bytes()
    if sha(incoming) != DIGEST:
        raise ValueError("incorrect subset")
    items = json.loads(incoming)
    if len(items) != 71 or len({(i, k) for i, k, _ in items}) != 71:
        raise ValueError("missing or duplicated item")
    out = []
    try:
        for i, k, req in items:
            out.append([i,k,*ask(req)])
            if len(out) % 10 == 0:
                print("adjudications", len(out), flush=True)
    finally:
        print("stage digest subset", sha(compact(out)), flush=True)
        print("reserved or spent", meter, flush=True)
        Path("usage.json").write_bytes(compact(meter))
        subprocess.run(["openssl","cms","-encrypt","-binary","-aes-256-cbc","-outform","DER",
                        "-out","results.cms",str(HERE / "receipt.crt")],input=compact(out),check=True)


if __name__ == "__main__":
    run()

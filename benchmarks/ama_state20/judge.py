"""Transport-only runner. No tools, logs of prompts, raw outputs or secrets."""
import concurrent.futures as cf
from collections import Counter
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

LIMIT = 3_000_000  # microdollars
CHOICES = [('gpt-5.4', 'none', 10, 15)]


class Unavailable(Exception):
    pass



LOCK = threading.Lock()
LEDGER = Counter()
CANCEL = threading.Event()
VERSIONS = Counter()


def reserve(amount):
    with LOCK:
        if CANCEL.is_set() or LEDGER['bound'] + amount > LIMIT:
            CANCEL.set()
            raise RuntimeError('stop')
        LEDGER['bound'] += amount
        LEDGER['attempts'] += 1


def query(key, prompt, config, pilot=False):
    model, effort, quarter, price = config
    body = json.dumps(dict(model=model, input=prompt, max_output_tokens=2048,
                           reasoning={'effort': effort}, service_tier='default', store=False),
                      ensure_ascii=False).encode()
    if len(body) > 18000:
        raise ValueError('oversized input')
    upper = ((len(body) + 2048)*quarter + 3)//4 + price*2048
    for attempt in range(5):
        if attempt and CANCEL.wait(3 * 2**attempt):
            break
        reserve(upper)
        c = http.client.HTTPSConnection('api.openai.com', timeout=105)
        try:
            c.request('POST', '/v1/responses', body, {
                'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
            r = c.getresponse()
            content = r.read(2_000_000)
        except (OSError, http.client.HTTPException):
            continue
        finally:
            c.close()
        if r.status != 200:
            print('HTTP', r.status, model, flush=True)
            if pilot and r.status in (403, 404):
                if r.status == 403:
                    raise RuntimeError('permission')
                raise Unavailable
            if r.status == 429:
                with LOCK:
                    LEDGER['bound'] -= upper
                    LEDGER['limited'] += 1
                continue
            if r.status >= 500:
                continue
            CANCEL.set()
            raise RuntimeError('HTTP ' + str(r.status))
        result = json.loads(content)
        u = result['usage']
        a, b = u['input_tokens'], u['output_tokens']
        if not (0 < a <= len(body) + 2048 and 0 <= b <= 2048):
            CANCEL.set()
            raise ValueError('invalid usage')
        with LOCK:
            LEDGER['bound'] -= upper - (a*quarter + 3)//4 - price*b
            LEDGER.update(input=a, output=b, received=1)
            VERSIONS[result['model']] += 1
        if result.get('status') != 'completed':
            raise ValueError('incomplete decision')
        text = ''.join(p['text'] for item in result['output'] for p in item.get('content', [])
                       if p.get('type') == 'output_text')
        if text.strip() not in ('yes', 'no') or result['model'] != 'gpt-5.4-2026-03-05':
            raise ValueError('unexpected model or decision')
        return text.strip()
    raise RuntimeError('transport failure')


def main():
    key = os.environ.pop('OPENAI_API_KEY', '').strip()
    data = Path('prompts.json').read_bytes()
    if not key:
        raise ValueError('invalid input')
    prompts = json.loads(data)
    if len(prompts) != 360 or not all(type(p) is str and p for p in prompts):
        raise ValueError('bad coverage')
    out = [None] * len(prompts)
    try:
        for config in CHOICES:
            try:
                out[0] = query(key, prompts[0], config, pilot=True)
                print('Selected', config[0], flush=True)
                break
            except Unavailable:
                continue
        if not out[0] or LEDGER['bound'] > 400000:
            raise ValueError('pilot failed')
        with cf.ThreadPoolExecutor(max_workers=16) as pool:
            futures = {pool.submit(query, key, prompts[i], config): i for i in range(1,len(out))}
            failed = 0
            for f in cf.as_completed(futures):
                if f.exception():
                    failed += 1
                    if failed >= 5:
                        CANCEL.set()
                        for pending in futures:
                            pending.cancel()
                        break
                else:
                    out[futures[f]] = f.result()
                if LEDGER['received'] % 250 == 0:
                    print('PROGRESS', dict(LEDGER), flush=True)
    finally:
        report = dict(LEDGER)
        report['models'] = dict(VERSIONS)
        report['present'] = sum(s is not None for s in out)
        print('USAGE', report, flush=True)
        Path('usage.json').write_text(json.dumps(report, sort_keys=True))
        subprocess.run(['openssl','cms','-encrypt','-binary','-aes-256-cbc','-outform','DER',
                        '-out','decisions.cms',str(Path(__file__).with_name('receipt.crt'))],
                       input=json.dumps(out).encode(),check=True)
    if report['present'] != len(prompts):
        raise ValueError('incomplete run')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        sys.exit(type(exc).__name__)

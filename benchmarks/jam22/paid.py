"""One frozen invocation per item. Stdlib only. Never print text or credentials."""
import concurrent.futures as cf
import hashlib
import http.client
import json
import os
from pathlib import Path
import sys
from threading import Lock, Event
import time

JUDGE = 'gpt-4o-mini-2024-07-18'
LOCK = Lock()
STOP = Event()


def run():
    phase = 'judge'
    cap = 400_000
    raw = Path('judge.jsonl').read_bytes()
    if hashlib.sha256(raw).hexdigest() != '270ac825b4d366353316b64ff7578ef5b863da3868745a61aaa222246dce4d9b':
        raise ValueError('unknown queue')
    jobs = raw.decode().split('\n')
    if jobs[-1] or len(jobs) != 501:
        raise ValueError('incomplete input')
    folder = Path(phase)
    folder.mkdir()
    account = dict(attempts=0, responses=0, reserved_or_spent=0, input=0, output=0,
                   rate_limits=0, incomplete=0, cap=cap)
    key = os.environ['OPENAI_API_KEY']
    endpoint = '/v1/chat/completions'

    def record():
        Path(phase + '-meter.json').write_text(json.dumps(account))

    def one(i):
        obj = json.loads(jobs[i])
        if obj['model'] != JUDGE:
            raise ValueError('unapproved model')
        raw = json.dumps(obj, ensure_ascii=False).encode()
        if len(raw) > 42000:
            raise ValueError('prompt size')
        maximum = obj['max_tokens']
        if maximum != 10:
            raise ValueError('output size')

        def price(a, b):
            return ((15*a + 60*b + 99)//100)

        upper = price(len(raw)+2048, maximum)
        for trial in range(9):
            if STOP.is_set():
                return
            if trial:
                if STOP.wait(min(65, 2**trial + i % 5)):
                    return
            with LOCK:
                if account['reserved_or_spent'] + upper > cap:
                    raise RuntimeError('stop before incremental cap')
                account['reserved_or_spent'] += upper
                account['attempts'] += 1
                record()
            conn = http.client.HTTPSConnection('api.openai.com', timeout=170)
            try:
                conn.request('POST', endpoint, raw, {'Content-Type':'application/json',
                                                    'Authorization':'Bearer ' + key})
                r = conn.getresponse()
                status, body = r.status, r.read(2_000_000)
            except (OSError, http.client.HTTPException):
                # Unknown billing stays fully reserved.
                continue
            finally:
                conn.close()
            if status == 429:
                with LOCK:
                    account['reserved_or_spent'] -= upper
                    account['rate_limits'] += 1
                    record()
                continue
            if status >= 500:
                continue
            if status != 200:
                raise RuntimeError('HTTP status %d' % status)
            data = json.loads(body)
            usage = data['usage']
            a = int(usage['prompt_tokens'])
            b = int(usage['completion_tokens'])
            if not (0 <= a <= len(raw)+2048 and 0 <= b <= maximum):
                raise ValueError('usage envelope')
            text = data['choices'][0]['message']['content']
            if not text or data.get('model') != JUDGE:
                raise ValueError('unusable judge result')
            if not isinstance(text, str):
                raise TypeError('text response expected')
            item = dict(answer=text, model=data['model'], input=a, output=b,
                        request=hashlib.sha256(raw).hexdigest())
            (folder / str(i)).write_text(json.dumps(item))
            with LOCK:
                account['input'] += a
                account['output'] += b
                account['reserved_or_spent'] -= upper-price(a,b)
                account['responses'] += 1
                account['incomplete'] += int(not text.strip())
                record()
                if account['responses'] % 50 == 0:
                    print(phase, account, flush=True)
            return
        raise RuntimeError('retry limit')

    try:
        with cf.ThreadPoolExecutor(max_workers=10) as pool:
            tasks = [pool.submit(one, i) for i in range(500)]
            for task in cf.as_completed(tasks):
                if task.exception() is not None:
                    STOP.set()
                    task.result()
        if account['responses'] != 500:
            raise RuntimeError('incomplete')
    finally:
        print('ACCOUNT', phase, account, flush=True)


if __name__ == '__main__':
    run()
    outcomes = []
    for i in range(500):
        row = json.loads((Path("judge") / str(i)).read_bytes())
        verdict = "yes" in row.pop("answer").strip().lower()
        outcomes.append(dict(correct=int(verdict), **row))
    Path('labels.json').write_text(json.dumps(outcomes))
    print('correct', sum(row['correct'] for row in outcomes), 'out of', len(outcomes))

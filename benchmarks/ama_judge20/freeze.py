"""Build (or replay) official AMA judge prompts with no network access."""
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import runpy
import statistics
import sys


def checked(path, expected):
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError('changed input ' + Path(path).name)
    return raw


def load(hub, questions, predictions):
    path = Path(hub) / 'utils' / 'evaluation_metrics.py'
    checked(path, '0586637d76b0547f09189078f500b5d0b27ca90ce5b722f4278d8d26f5d783b6')
    compute = runpy.run_path(str(path))['compute_llm_as_judge']
    raw = checked(predictions, 'd79e3ec8ee93c339cd41a213052fc2f3a65184cbff7dab1324fdebfbf9e3c40a')
    rows = [json.loads(x) for x in Path(questions).read_bytes().splitlines()]
    a = [json.loads(x) for x in raw.splitlines()]
    if len(rows) != 208 or len(a) != 208:
        raise ValueError('incomplete episodes')
    return rows, a, compute


def run(hub, questions, predictions, output, responses=None):
    rows, a, compute = load(hub, questions, predictions)
    replies = None if not responses else json.loads(Path(responses).read_text())
    prompts, cells, old, decisions, seen = [], Counter(), Counter(), Counter(), set()

    class Client:
        def query(self, prompt, temperature, max_tokens):
            if temperature != 0 or max_tokens != 2048:
                raise ValueError('judge interface changed')
            prompts.append(prompt)
            return 'no' if replies is None else replies[len(prompts)-1]

    client = Client()
    for source, original in zip(rows, a, strict=True):
        if str(source['episode_id']) != original['episode_id']:
            raise ValueError('episode mismatch')
        flags = []
        for qa, key, answer, first in zip(
            source['qa_pairs'], original['question_uuid_list'], original['answer_list'],
            original['llm_as_judge_score_list'], strict=True
        ):
            if qa['question_uuid'] != key or key in seen:
                raise ValueError('question mismatch')
            seen.add(key)
            with redirect_stdout(StringIO()):
                value = compute(
                    question=qa['question'], golden_answer=qa['answer'],
                    predicted_answer=answer, judge_client=client,
                    task_description=source['task'], task_type=source['task_type'],
                    episode_id=str(source['episode_id']))
            if value not in (0, 1):
                raise ValueError('unexpected fallback')
            now = value == 1
            flags.append(now)
            decisions['both' if first and now else 'gain' if now else 'loss' if first else 'neither'] += 1
            cell = source['domain'].upper() + '_' + qa['type']
            cells[cell] += 1
            old[cell] += int(now)
        original['llm_as_judge_score_list'] = flags
    if len(prompts) != 2496 or len(cells) != 24:
        raise ValueError('incomplete release')
    data = json.dumps(prompts, ensure_ascii=False, separators=(',', ':')).encode()
    print('input digest', sha256(data).hexdigest(), len(data))
    if replies is None:
        Path(output).write_bytes(data)
    else:
        if len(replies) != 2496:
            raise ValueError('incomplete rejudge')
        Path(output).write_bytes(b''.join(json.dumps(x,ensure_ascii=False).encode()+b'\n' for x in a))
        scores = {k: round(old[k]/v, 4) for k, v in cells.items()}
        print(json.dumps(dict(cells=scores, agreement=decisions,
                              correct=sum(old.values()), mean=statistics.mean(scores.values()))))


if __name__ == '__main__':
    run(*sys.argv[1:])

"""Replace a complete domain by a fixed retrieval policy. No per-item selection."""
from pathlib import Path
import json
from hashlib import sha256
import sys


def load(path):
    return [json.loads(x) for x in Path(path).read_bytes().splitlines() if x.strip()]


def combine(base, questions, predictions, decisions, target):
    if sha256(Path(base).read_bytes()).hexdigest() != '871cfd95debbf61a8c1aec08e5bff9eca6486dfb0ff548644d67df92bf016dd7':
        raise ValueError('incorrect baseline')
    current = load(base)
    rows = load(questions)
    trial = load(predictions)
    decisions = json.loads(Path(decisions).read_bytes())
    if (len(rows), len(current), len(trial), len(decisions)) != (208, 208, 30, 360):
        raise ValueError("incomplete trial")
    if set(decisions) != {'yes', 'no'}:
        raise ValueError("unexpected judge responses")
    part = 0
    for i, (old, source) in enumerate(zip(current, rows, strict=True)):
        if str(source['episode_id']) != old['episode_id']:
            raise ValueError("episode mismatch")
        if source['domain'].upper() != 'EMBODIED_AI':
            continue
        new = trial[part]
        if (new['episode_id'], new['question_uuid_list']) != (old['episode_id'], old['question_uuid_list']):
            raise ValueError("misaligned answers")
        new['llm_as_judge_score_list'] = [s == 'yes' for s in decisions[12*part:12*part+12]]
        current[i] = new
        part += 1
    if part != 30:
        raise ValueError('incomplete split')
    raw = b''.join(json.dumps(row, ensure_ascii=False).encode() + b'\n' for row in current)
    Path(target).write_bytes(raw)
    print(sha256(raw).hexdigest())


if __name__ == '__main__':
    combine(*sys.argv[1:])

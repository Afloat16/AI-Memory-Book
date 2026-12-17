"""Audit a frozen run *after* judging. Never feed this analysis to retrieval."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys


def check(report, source, inputs):
    def verified(name, path):
        raw = Path(path).read_bytes()
        if sha256(raw).hexdigest() != report['digests'][name]:
            raise ValueError('wrong release or input stream')
        return raw

    original = json.loads(verified("source.json", source))
    prompts = verified("inputs.jsonl", inputs).splitlines()
    totals = {}
    for obj, input_line, (qid, _, correct) in zip(original, prompts, report['outcomes'], strict=True):
        if sha256(obj['question_id'].encode()).hexdigest() != qid:
            raise ValueError('order mismatch')
        observed = json.loads(input_line)
        visible = Counter((item['date'], turn['role'],turn['content'])
                          for item in observed['history'] for turn in item['turns'])
        labeled = Counter((date, t['role'], t['content'])
                          for date, session in zip(obj['haystack_dates'], obj['haystack_sessions'],strict=True)
                          for t in session if t.get('has_answer') is True)
        retained = sum((labeled & visible).values())
        if '_abs' in obj['question_id']:
            label = 'abstention'
        elif not labeled:
            label = 'unmarked'
        elif retained == sum(labeled.values()):
            label = 'all'
        elif not retained:
            label = 'none'
        else:
            label = 'some'
        for kind in ['overall', obj['question_type']]:
            bucket = totals.setdefault(kind, {}).setdefault(label, {'n':0, 'misses':0})
            bucket['n'] += 1
            bucket['misses'] += 1 - correct
    if sum(t['n'] for t in totals['overall'].values()) != report['total']:
        raise ValueError('coverage mismatch')
    return totals


if __name__ == '__main__':
    print(json.dumps(check(json.loads(Path(sys.argv[1]).read_bytes()), sys.argv[2], sys.argv[3]),
                     indent=2,sort_keys=True))

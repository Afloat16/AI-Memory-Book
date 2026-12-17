"""Offline phases. Never expose reference texts or hypotheses in the public report."""
import hashlib
import json
import os
from pathlib import Path
import sys
from collections import Counter

import official_mini as official


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(folder, i):
    return json.loads((Path(folder) / str(i)).read_bytes())


def main(phase):
    if os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("run without credentials")
    ref = [json.loads(s) for s in Path("references.jsonl").read_bytes().splitlines()]
    if len(ref) != 500 or len({r['question_id'] for r in ref}) != 500:
        raise RuntimeError("incomplete references")
    if phase == 'prepare':
        fn = official.load_prompt(Path(__file__).with_name("evaluate_qa.py"))
        with open("hypotheses.jsonl", "x") as archive, open("judge.jsonl", "x") as out:
            for i, q in enumerate(ref):
                text = read("read", i)['answer']
                archive.write(json.dumps(dict(question_id=q['question_id'],hypothesis=text)) + '\n')
                out.write(json.dumps(official.payload(fn, q, text)) + '\n')
        print("Predictions frozen", sha(Path("hypotheses.jsonl").read_bytes()))
    elif phase == 'summarize':
        report = {}
        for name in ('read','judge'):
            raw = json.loads(Path(name+'-meter.json').read_bytes())
            if raw['responses'] != 500 or raw['reserved_or_spent'] > raw['cap']:
                raise RuntimeError("incomplete phase")
            report[name] = {k:v for k,v in raw.items() if k not in ('cap','reserved_or_spent')}
        types = Counter()
        correct = Counter()
        outcomes = []
        for i,q in enumerate(ref):
            ans, result = read('read', i), read('judge', i)
            if result['model'] != official.MODEL:
                raise RuntimeError('judge version mismatch')
            task = q['question_type']
            verdict = official.label(result['answer'])
            types[task] += 1
            correct[task] += int(verdict)
            outcomes.append([sha(q['question_id'].encode()), sha(ans['answer'].encode()), int(verdict)])
        report.update(reader_models=dict(Counter(read('read',i)['model'] for i in range(500))),
                      judge_model=official.MODEL, total=len(outcomes), correct=sum(correct.values()),
                      questions_by_type=types, correct_by_type=correct,
                      percent=sum(correct.values())/5,
                      digests={n:sha(Path(n).read_bytes()) for n in
                               ('source.json','inputs.jsonl','hypotheses.jsonl','judge.jsonl')})
        print('AGGREGATE',json.dumps(report,sort_keys=True))
        for n in range(0,500,25):
            print('OUTCOMES',n,json.dumps(outcomes[n:n+25], separators=(',',':')))
        report['outcomes']=outcomes
        Path('report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    else:
        raise ValueError(phase)


if __name__ == "__main__":
    main(sys.argv[1])

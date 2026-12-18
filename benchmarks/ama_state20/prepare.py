"""Freeze one complete domain. Keep judge inputs separate until after answering."""
import hashlib
import json
from pathlib import Path
import sys

from ledger import render, restore
from release import fetch


def prepare(rows):
    part = [r for r in rows if r['domain'].upper() == 'EMBODIED_AI']
    if len(rows) != 208 or len(part) != 30:
        raise ValueError("wrong split")
    reader, judge = [], []
    for r in part:
        steps = r['trajectory']
        if [t['turn_idx'] for t in steps] != list(range(len(steps))):
            raise ValueError('step mismatch')
        pairs = [(t['action'], t['observation']) for t in steps]
        ledger = render(pairs)
        if restore(ledger) != pairs:
            raise ValueError('lossy render')
        qs = r['qa_pairs']
        ids = [q['question_uuid'] for q in qs]
        if len(set(ids)) != 12:
            raise ValueError("question count")
        context = "Goal (quoted): " + r['task'] + "\nIndexed history (quoted):\n" + ledger
        reader.append([str(r['episode_id']), ids, [q['question'] for q in qs], context])
        judge.append([r['task'], r['task_type'], [q['answer'] for q in qs]])
    for name, data in [('reader.json', reader), ('gold.json', judge)]:
        raw = json.dumps(data, ensure_ascii=False).encode()
        print(name, hashlib.sha256(raw).hexdigest(), len(raw))
        Path(name).write_bytes(raw)


if __name__ == "__main__":
    prepare(json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else fetch())

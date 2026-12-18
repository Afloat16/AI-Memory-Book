"""Select all four remaining development domains, independent of answers or prior judgments."""
import json
import sys
from pathlib import Path

from memory_book.trajectory import Step, TrajectoryIndex
from release import fetch


def clip(text, n, tail=False):
    if len(text) <= n:
        return text
    return '…' + text[-n:] if tail else text[:n] + '…'


def context(turns, task, questions):
    if [t['turn_idx'] for t in turns] != list(range(len(turns))):
        raise ValueError('Nonsequential trajectory')
    steps = [Step(str(t['action'] or ''), str(t['observation'] or '')) for t in turns]
    records = ['Goal (quoted data): ' + task]
    # Keep the execution trace legible even when tool output dominates. Trace
    # entries point back to the original rows. No generated text or inferred state.
    trace = []
    previous = {}
    for i, s in enumerate(steps):
        item = [i, clip(s.action, 104)]
        if s.observation in previous:
            item.append(['same observation', previous[s.observation]])
        elif s.observation:
            previous[s.observation] = i
            if len(s.action) >= 16:
                item.append(clip(s.observation.strip(), 72, tail=True))
        trace.append(json.dumps(item, ensure_ascii=False, separators=(',', ':')))
    records.append('Trace [step, action prefix, optional observation suffix or exact link]\n'
                   + '\n'.join(trace))
    limit = 210000 - len('\n'.join(records).encode())
    raw = '\n'.join(f'Step {i} action: {s.action}\nObservation: {s.observation}'
                    for i, s in enumerate(steps))
    if len(raw.encode()) <= limit:
        records.append(raw)
    else:
        with TrajectoryIndex(steps) as index:
            records.append(index.focus(questions, max_bytes=limit, complete_actions=True).text)
    return '\n'.join(records)


def prepare(rows):
    if len(rows) != 208 or len({r['episode_id'] for r in rows}) != 208:
        raise ValueError('Wrong episode set')
    rows = [r for r in rows if r['domain'].upper() not in ('GAME', 'SOFTWARE')]
    if len(rows) != 142:
        raise ValueError('Unexpected domain size')
    seen = set()
    with open('work.jsonl', 'x') as f:
        for r in rows:
            qs = r['qa_pairs']
            prompts = [q['question'] for q in qs]
            ids = [q['question_uuid'] for q in qs]
            if len(qs) != 12 or len(set(ids) - seen) != 12:
                raise ValueError('Wrong question set')
            seen.update(ids)
            evidence = context(r['trajectory'], r['task'], prompts)
            print(json.dumps([r['episode_id'], ids, prompts, [evidence], [q['answer'] for q in qs],
                              r['domain'].upper(), [q['type'] for q in qs]], ensure_ascii=False), file=f)
    print('INFO prepared', len(rows), len(seen))


if __name__ == '__main__':
    prepare(json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else fetch())

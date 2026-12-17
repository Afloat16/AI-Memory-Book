"""Create public trajectory windows with no access to answer text during retrieval."""
import json
import sys
from pathlib import Path
from release import fetch


def contexts(turns, questions):
    """Use full original steps when possible, then bounded trajectory evidence."""
    from memory_book.trajectory import Step, trajectory_evidence

    if [t['turn_idx'] for t in turns] != list(range(len(turns))):
        raise ValueError('Nonsequential trajectory')
    steps = [Step(str(t['action'] or ''),str(t['observation'] or '')) for t in turns]
    raw = '\n'.join(f'Step {i} action: {s.action}\nObservation: {s.observation}'
                    for i,s in enumerate(steps))
    if len(raw.encode()) <= 142000:
        yield raw
    else:
        yield trajectory_evidence(steps, questions, max_bytes=142000).text


def prepare(rows):
    if len(rows)!=208 or len({r['episode_id'] for r in rows})!=208:
        raise ValueError('Wrong episode set')
    seen=set()
    with open('work.jsonl','x') as f:
        for r in rows:
            qs=r['qa_pairs']
            prompts=[p['question'] for p in qs]
            ids=[p['question_uuid'] for p in qs]
            if len(qs)!=12 or len(set(ids)-seen)!=12:
                raise ValueError('Wrong question set')
            seen.update(ids)
            windows=list(contexts(r['trajectory'],prompts))
            print(json.dumps([r['episode_id'],ids,prompts,windows,[q['answer'] for q in qs]],ensure_ascii=False),file=f)
    print('INFO prepared',len(rows),len(seen))


if __name__=='__main__':
    prepare(json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv)>1 else fetch())

"""Create public trajectory windows with no access to answer text during retrieval."""
import json
import sys
from pathlib import Path
from release import fetch


def contexts(turns, questions):
    """Two chronological windows reuse one trajectory index."""
    from memory_book.trajectory import Step, TrajectoryIndex

    if [t['turn_idx'] for t in turns] != list(range(len(turns))):
        raise ValueError('Nonsequential trajectory')
    steps = [Step(str(t['action'] or ''),str(t['observation'] or '')) for t in turns]
    with TrajectoryIndex(steps) as index:
        for start in (0,6):
            yield index.search(questions[start:start+6], max_bytes=32000).text


def prepare(rows):
    if len(rows)!=208 or len({r['episode_id'] for r in rows})!=208:
        raise ValueError('Wrong episode set')
    rows=[r for r in rows if r['domain'].upper() in ('SOFTWARE','GAME')]
    if len(rows)!=66:
        raise ValueError('unexpected domain size')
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

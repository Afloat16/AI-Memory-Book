"""Select trajectory excerpts before any model calls. Works on public inputs only."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

from memory_book.document_index import Document, DocumentIndex
from release import fetch


def clip(text, n):
    b = text.encode()
    if len(b) <= n:
        return text
    return b[:n * 3 // 4].decode(errors='ignore') + ' ... ' + b[-n // 4:].decode(errors='ignore')


def contexts(turns, questions):
    """Combine a chronological record with balanced retrieval for each query."""
    if [t['turn_idx'] for t in turns] != list(range(len(turns))):
        raise ValueError('Nonsequential trajectory')
    docs, blocks, actions, seen = [], {}, [], {}
    for i, turn in enumerate(turns):
        action = str(turn['action'] or '')
        obs = str(turn['observation'] or '')
        actions.append(action)
        if obs and obs in seen:
            observation = f'[identical to observation {seen[obs]}]'
        else:
            seen[obs] = i
            observation = obs
        blocks[i, -1] = action
        for j in range(0, max(1, len(observation)), 1450):
            blocks[i, j] = observation[j:j+1450]
            text = (action if j == 0 else action[:120]) + '\n' + observation[max(0,j-100):j+1450]
            if text.strip():
                docs.append(Document(f'{i}-{j}', text.replace(chr(0),' ')))
    with DocumentIndex(docs) as index:
        for start in range(0, len(questions), 6):
            priority = Counter()
            for q in questions[start:start+6]:
                for num in re.findall(r'(?i)\b(?:steps?|turns?|through|and|to|from)\s*#?\s*(\d{1,4})\b', q):
                    for delta, gain in [(0,1000),(-1,55),(1,55)]:
                        i = int(num)+delta
                        if 0 <= i < len(turns):
                            priority[i,-1] += gain
                            priority[i,0] += gain
                for rank, hit in enumerate(index.search(q, limit=24)):
                    i,j = map(int,hit.document.key.split('-'))
                    weight = 150/(rank+1)
                    priority[i,j] += weight
                    priority[i,-1] += weight/2
                    if (i,j+1450) in blocks:
                        priority[i,j+1450] += weight/6
            # Reserve a concise prefix and suffix at every step. Upgrade
            # excerpts in priority order, then backfill chronologically.
            width = min(450, 31000 // len(turns))
            chosen = {(i,j):clip(t,width if j==-1 else width//2)
                      for (i,j),t in blocks.items() if j <= 0}
            left = 94500 - sum(len(t.encode())+18 for t in chosen.values())
            for key in sorted(blocks, key=lambda k:-priority[k]):
                old = len(chosen.get(key,'').encode())
                if left < 120:
                    break
                text = clip(blocks[key],min(6500, old+left-30))
                chosen[key] = text
                left -= len(text.encode())-old+18
            lines = []
            for (i,j), text in sorted(chosen.items()):
                if j == -1:
                    lines.append(f'Step {i} action: {text}')
                elif text:
                    lines.append(f'Obs[{j}]: {text}')
            yield '\n'.join(lines)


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

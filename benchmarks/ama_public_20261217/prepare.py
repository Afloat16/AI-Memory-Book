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
    actions = [str(t['action'] or '') for t in turns]
    observations = [str(t['observation'] or '') for t in turns]
    if [t['turn_idx'] for t in turns] != list(range(len(turns))):
        raise ValueError('Nonsequential trajectory')
    width = min(420, max(24, 13500 // len(turns)))
    outline = '\n'.join(f'{i} {clip(v,width)}' for i, v in enumerate(actions))
    docs = []
    for i, (act, obs) in enumerate(zip(actions, observations)):
        for j in range(0, max(len(obs), 1), 1600):
            body = (act if j == 0 else act[:150]) + '\n' + obs[max(j-120,0):j+1600]
            if body.strip():
                docs.append(Document(f'{i}-{j}', body.replace(chr(0),' ')))
    with DocumentIndex(docs) as index:
        for start in range(0,len(questions),4):
            batch = questions[start:start+4]
            priority = Counter()
            for q in batch:
                for num in re.findall(r'(?i)\b(?:steps?|turns?|through|and|to)\s*#?(\d{1,4})\b', q):
                    for delta, gain in [(0,1000),(-1,12),(1,12)]:
                        i=int(num)+delta
                        if 0<=i<len(turns):
                            priority[(i,0)]+=gain
                for rank, hit in enumerate(index.search(q, limit=18)):
                    i,j=map(int,hit.document.key.split('-'))
                    priority[(i,j)]+=80/(rank+1)
            chosen={}
            budget=43800-len(outline.encode())
            for (i,j),score in priority.most_common():
                text=f'{i} action: {clip(actions[i],1400)}\nobservation offset {j}: {observations[i][j:j+1750]}'
                chosen[(i,j)] = clip(text,min(budget,3000 if score>=1000 else 1900))
                budget-=len(chosen[(i,j)].encode())+10
                if budget<220:
                    break
            yield 'Action timeline (long actions abbreviated)\n'+outline+'\nSelected evidence\n'+'\n'.join(chosen[k] for k in sorted(chosen))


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

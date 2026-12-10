from memory_bench.memory.ai_memory_book_passage import *
from memory_bench.memory.ai_memory_book_passage import _parts, _STOP, _WORD, _RELATED, _windows as _old_windows
from collections import Counter,defaultdict
from functools import lru_cache
import difflib,math,re,sqlite3
from bisect import bisect_left,bisect_right
from routing import _route

class Porter:
    def __init__(self):
        self.cache={}
    def __call__(self,words):
        missing=list(dict.fromkeys(w for w in words if w not in self.cache))
        if missing:
            with sqlite3.connect(':memory:') as db:
                db.execute("CREATE VIRTUAL TABLE text USING fts5(content, tokenize='porter unicode61')")
                db.execute("CREATE VIRTUAL TABLE vocab USING fts5vocab(text,'instance')")
                db.executemany('INSERT INTO text(rowid,content) VALUES (?,?)',enumerate(missing,1))
                entries=defaultdict(list)
                for term,doc,_,offset in db.execute('SELECT * FROM vocab ORDER BY doc,offset'):
                    entries[doc].append(term)
                self.cache.update((word,' '.join(entries.get(i,[word])))for i,word in enumerate(missing,1))
        return [self.cache[w]for w in words]

PORTER=Porter()

def _words(text):
    return PORTER([w for w in _WORD.findall(text.casefold()) if len(w)>1 and w not in _STOP])
_CONCEPTS=tuple(tuple(dict.fromkeys(_words(x)))for x in _RELATED)

def _index(text,counter):
    ids=counter.encoding.encode_ordinary(text)
    decoded,offsets=counter.encoding.decode_with_offsets(ids)
    assert decoded==text
    offsets.append(len(text))
    PORTER(list(set(_WORD.findall(text.casefold()))))
    sections=[]
    for match in re.finditer(r'(?:Section\s+)?\b\d{1,2}\.\d{1,2}\.?\s+([A-Z][^\n.;:]{2,110})(?:[.;:]|\n)',text):
        sections.append((bisect_left(offsets,match.start()),_words(match[1])))
    positions=[x[0]for x in sections]
    blocks=[]
    for i in range(0,len(ids),80):
        chunk=text[offsets[i]:offsets[min(i+160,len(ids))]]
        terms=_words(chunk)
        definitions=[set(_words(m))for m in re.findall(r'[“"]([^”"\n]{1,60})[”"]\s+(?:shall\s+)?(?:means?|refers?\s+to|includes?|is|has\s+the\s+meaning)\b',chunk,re.I)]
        lines=chunk.splitlines()
        listing=len(lines)>=5 and sum(len(l)<90 for l in lines)>.8*len(lines)
        heading_index=bisect_right(positions,i+80)-1
        heading=sections[heading_index]if heading_index>=0 else (0,[])
        blocks.append((i+80,Counter(terms),frozenset(zip(terms,terms[1:])),definitions,listing,heading))
    return offsets,blocks

# Scoring weights are public development parameters.
SYN=.36
PAIR=1.0
COVER=.22
DEFINITION=60
PENALTY=.7
HEADER=2
ANCHOR=.95
DENSITY=.15

def _scores(question,blocks):
    words=_words(question)
    vocab=dict.fromkeys(t for _,bag,*_ in blocks for t in bag)
    words=[(difflib.get_close_matches(w,vocab,1,cutoff=.88) or [w])[0]if len(w)>=6 and w not in vocab else w for w in words]
    defining='defin' in question.casefold() or 'meaning'in question.casefold()
    exact=dict.fromkeys(words,1.0)
    weights=exact.copy()
    for concept in _CONCEPTS:
        if exact.keys()&set(concept):
            for term in concept:weights.setdefault(term,SYN)
    df=Counter(t for _,bag,*_ in blocks for t in weights if t in bag)
    for t in weights:weights[t]*=1+math.log((len(blocks)+1)/(1+df[t]))
    bigrams=frozenset(zip(words,words[1:]))
    ranking=[]
    for center,bag,pairs,definitions,listing,heading in blocks:
        lexical=sum(w*2*bag[t]/(1+bag[t])for t,w in weights.items() if t in bag)
        phrase=sum(weights[a]+weights[b]for a,b in sorted(bigrams &pairs))
        score=(lexical+PAIR*phrase)*(1+COVER*len(exact.keys()&bag.keys()))
        if defining:score+=DEFINITION*max((len(exact.keys()&d)/len(d)for d in definitions if d),default=0)
        heading_score=sum(weights[w]for w in dict.fromkeys(heading[1])if w in weights)
        score+=HEADER*heading_score
        ranking.append((score*(PENALTY if listing else 1),center))
    anchors={}
    for (score, center), block in zip(ranking,blocks):
        start, head=block[-1]
        if start and set(head)&weights.keys():
            anchors[start+80]=max(anchors.get(start+80,0),score*ANCHOR)
    return ranking+[(s,c)for c,s in anchors.items()]

def _centers(question,blocks):
    return [c for _,c in sorted(_scores(question,blocks),key=lambda v:(-v[0],v[1]))]

def _windows(text,index,question,k,budget,counter):
    # Frozen previous policy, new lexical normalizer and score only.
    offsets,blocks=index
    n=len(offsets)-1
    if not k or not n or not budget or not text.strip():return []
    if n<=budget:return [(0,len(text))]
    scores=_scores(question,blocks)
    density=DENSITY if len({b[-1][0]for b in blocks})>=4 else 0
    radius=budget/max(1,k)
    ordered=sorted((c,s)for s,c in scores)
    points=[c for c,s in ordered]
    adjusted=[]
    for score,c in scores:
        a=bisect_left(points,c-radius)
        b=bisect_right(points,c+radius)
        local=sum(s*(1-abs(cc-c)/radius)for cc,s in ordered[a:b])
        adjusted.append((score+density*local,c))
    centers=[c for _,c in sorted(adjusted,key=lambda v:(-v[0],v[1]))]
    gaps=[(0,n)];selected=[];remaining=budget
    for _ in range(min(k,budget)):
        if not gaps or remaining<=0:break
        target=max(1,(remaining-3*(k-len(selected)-1))//(k-len(selected)))
        threshold=min(target,max(b-a for a,b in gaps))
        candidate=next(((c,a,b)for c in centers for a,b in gaps if a<=c<b and b-a>=threshold),None)
        if candidate is None:
            a,b=max(gaps,key=lambda g:g[1]-g[0]);c=(a+b)//2
        else:c,a,b=candidate
        width=min(target,b-a)
        while width:
            start=max(a,min(c-width//2,b-width));stop=start+width
            left,right=offsets[start],offsets[stop];piece=text[left:right]
            usage=counter.count('\n\n'.join([text[x:y]for x,y in selected]+[piece]))
            if not piece.strip():width=0;break
            if usage<=budget:break
            width-=max(1,usage-budget)
        if not width:break
        selected.append((left,right));remaining=budget-usage
        gaps.remove((a,b));gaps.extend((x,y)for x,y in ((a,start),(stop,b))if x<y)
    return selected

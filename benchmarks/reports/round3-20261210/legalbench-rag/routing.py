from memory_bench.memory.ai_memory_book_passage import _route as old_route, _WORD
from collections import defaultdict
import re
from functools import lru_cache

def initials(heading):
    values=set()
    for line in heading[:1500].splitlines():
        words=_WORD.findall(line)
        if 2<=len(words)<=12:
            upper=''.join(w[0]for w in words if w[0].isupper())
            if len(upper)>=2:values.add(upper)
    # Neighboring capitalized words can represent parties and institutions.
    for m in re.finditer(r'\b(?:[A-Z][a-z]+(?:\s+|,\s*)){1,7}[A-Z][a-z]+\b',heading[:1500]):
        names=m[0].split()
        for length in range(2,min(len(names)+1,5)):
            for i in range(len(names)-length+1):values.add(''.join(x[0]for x in names[i:i+length]))
    return values

@lru_cache(8)
def directory(db,scope):
    return [(row,initials(head))for row,head in db.execute('SELECT rowid,heading FROM works WHERE scope=?',(scope,))]

@lru_cache(256)
def _route(db,source,scope):
    baseline=old_route(db,source,scope)
    # Recognize two or more independently supported uppercase initialisms.
    requested=set(re.findall(r'(?<![A-Za-z])[A-Z]{2,}(?![A-Za-z])',source))
    if len(requested)<2:return baseline
    ranked=[]
    for row,names in directory(db,scope):
        matches=requested&names
        ranked.append((len(matches),sum(len(x)for x in matches),row==baseline,row))
    ranked.sort(reverse=True)
    if ranked and ranked[0][0]>=2 and (len(ranked)<2 or ranked[0][:2]>ranked[1][:2]):return ranked[0][-1]
    return baseline

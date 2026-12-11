from experiment import *
rows=[json.loads(l)for l in gzip.open(ROOT/'baseline-dev.jsonl.gz')]
by={q.id:q for q in QUERIES if q.id in PART['dev_query_ids']}
groups=defaultdict(list)
for r in rows:
 q=by[r['id']]
 if q.meta['group']=='privacy_qa':
  did=q.gold_ids[0]
  groups[did].append(r['score'])
for did,v in groups.items():
 d=next(d for d in DOCS if d.id==did)
 print(did,d.content[:60],C.count(d.content),len(v),statistics.mean(v))

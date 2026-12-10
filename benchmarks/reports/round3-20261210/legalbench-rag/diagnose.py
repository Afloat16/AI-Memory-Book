from experiment import *
before={r['id']:r for r in [json.loads(l)for l in gzip.open(ROOT/'baseline-dev.jsonl.gz')]}
seen=set()
for q in QUERIES:
 if q.id not in PART['dev_query_ids']:continue
 r=before[q.id];title,ask=prior._parts(q.query)
 if DOCS[r['route']-1].id not in q.gold_ids and title not in seen:
  seen.add(title)
  print('\nWRONG',title,flush=True)
  for did in q.gold_ids:
   doc=next(x for x in DOCS if x.id==did)
   print('GOLD HEADER',doc.content[:750])
  doc=DOCS[r['route']-1];print('GOT HEADER',doc.content[:400])
 if r['score']<.2 and q.meta['group']=='maud':
  print('\nLOW',q.query)

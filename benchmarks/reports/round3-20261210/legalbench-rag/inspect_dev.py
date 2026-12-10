from experiment import *
rows=[json.loads(l)for l in gzip.open(ROOT/'porter-dev.jsonl.gz')]
by={q.id:q for q in QUERIES if q.id in PART['dev_query_ids']}
for r in rows:
 q=by[r['id']]
 if q.meta['group']=='maud' and r['score']<.2:
  print('\nQUERY',q.query)
  print('GOT',DOCS[r['route']-1].content[r['spans'][0][0]:r['spans'][0][0]+400].replace('\n',' '))
  src,a,b=DATA.suite('mini').spans[q.id][0]
  doc=next(d for d in DOCS if d.id==src)
  print('GOLD',doc.content[max(0,a-200):min(b,a+700)].replace('\n',' '))

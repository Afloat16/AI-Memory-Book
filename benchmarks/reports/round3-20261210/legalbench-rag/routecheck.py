from experiment import *
import routing
seen={}
for q in QUERIES:
 if q.id not in PART['dev_query_ids']:continue
 source,_=prior._parts(q.query)
 row=routing._route(DB,source,prior._project(q.user_id))
 before=prior._route(DB,source,prior._project(q.user_id))
 if row!=before and source not in seen:
  print(source,'change',DOCS[before-1].id,'->',DOCS[row-1].id,'expected',q.gold_ids)
  seen[source]=row
print('done')

from experiment import *
import ranker
for did in PART['dev_doc_ids']:
 doc=next(d for d in DOCS if d.id==did)
 index=ranker._index(doc.content,C)
 group=next(q.meta['group']for q in QUERIES if did in q.gold_ids)
 print(did,group,len(index[0]),len(set(r[-1][0]for r in index[1])))

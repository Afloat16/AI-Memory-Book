from pathlib import Path
import os,sys,sqlite3,hashlib,json,time,statistics,gzip
from functools import lru_cache
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
os.environ['AMB_KNOWLEDGE_CACHE']=str(ROOT/'benchmark-data/knowledge-cache')
os.environ['MEMORY_BOOK_TEXT_BACKEND']='native'
from memory_bench.dataset import get_dataset
from memory_bench.models import Document
from memory_bench.memory import ai_memory_book_passage as P
from memory_book.token_budget import TokenCounter
from rerank import CrossEncoder
c=TokenCounter('cl100k_base')
model=CrossEncoder()
ds=get_dataset("legalbench-rag")
docs=ds.load_documents('mini')
queries=ds.load_queries('mini')
split=json.loads((ROOT/'legal-r3/split.json').read_bytes())
rows=[q for q in queries if q.id in split['dev_query_ids']]
db=sqlite3.connect('file:'+str(ROOT/'agent-memory-benchmark/outputs/legalbench-rag/ai-memory-book-passage/_store/mini/all/document-directory.sqlite3')+'?immutable=1',uri=True)
sys.path.insert(0,str(ROOT/"legal-r3"))
from ai_memory_book_sections import _route
P._route=_route
original=P._centers
index={}
outs=defaultdict(list)
cache=Path(__file__).with_name('cache');cache.mkdir(exist_ok=True)
mix=float(sys.argv[1]) if len(sys.argv)>1 else 0.0
tag='cross-sections'+str(mix)
now=time.time()
for j,q in enumerate(rows):
 s,question=P._parts(q.query)
 i=P._route(db,s,P._project(q.user_id))
 if i not in index:
  doc=docs[i-1];index[i]=P._index(doc.content,c)
 doc=docs[i-1];offsets,blocks=index[i]
 n=len(offsets)-1
 if n<=4096:
  selected=[(0,len(doc.content))]
 else:
  order=original(question,blocks)
  centers=list(dict.fromkeys(order[:64]+[min(n-1,max(0,int((t+.5)*n/24)))for t in range(24)]))
  pieces=[doc.content[offsets[max(0,x-160)]:offsets[min(n,x+160)]]for x in centers]
  key=hashlib.sha256(json.dumps([q.query,doc.content,centers]).encode()).hexdigest()
  f=cache/(key+'.json')
  if f.exists():scores=json.loads(f.read_bytes())
  else:scores=model.predict(question,pieces);f.write_text(json.dumps(scores))
  # Preserve all words and tune only the prior ranking's contribution on development.
  lookup={v:k for k,v in enumerate(order)}
  score=[v+mix/(1+lookup.get(center,1000)/8) for center,v in zip(centers,scores)]
  ranking=[center for _,center in sorted(zip(score,centers),key=lambda pair:(-pair[0],pair[1]))]
  P._centers=lambda question,blocks:ranking
  selected=P._windows(doc.content,index[i],question,5,4096,c)
  P._centers=original
 found=[Document(doc.id,doc.content[a:b])for a,b in selected]
 ok,reason,value=ds.score_retrieval(q,found)
 tokens=c.count('\n\n'.join(h.content for h in found))
 assert tokens<=4096
 row=dict(id=q.id,score=value,group=q.meta['group'],tokens=tokens)
 outs[q.meta['group']].append(row)
 if j%50==49:print(j+1,round(time.time()-now,1),flush=True)
out=[r for group in outs.values()for r in group]
info=dict(tag=tag,mode='development',score=statistics.mean(r['score']for r in out),groups={g:statistics.mean(r['score']for r in rs)for g,rs in outs.items()},seconds=time.time()-now,split_sha256=hashlib.sha256((ROOT/'legal-r3/split.json').read_bytes()).hexdigest(),script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
print(info)
Path(__file__).with_name(tag+'.json').write_text(json.dumps(info,indent=2)+'\n')
Path(__file__).with_name(tag+'.jsonl.gz').write_bytes(gzip.compress(('\n'.join(json.dumps(r)for r in out)+'\n').encode(),mtime=0))

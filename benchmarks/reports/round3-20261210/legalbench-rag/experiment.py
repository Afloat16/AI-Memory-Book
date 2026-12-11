import os
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
os.environ['AMB_KNOWLEDGE_CACHE']=str(BASE/'benchmark-data/knowledge-cache')
os.environ['AI_MEMORY_BOOK_REPO']=str(BASE/'core-native-856775d4')
os.environ['MEMORY_BOOK_TEXT_BACKEND']='native'
import json,hashlib,sqlite3,sys,statistics,time,gzip
from collections import defaultdict
from memory_bench.dataset import get_dataset
from memory_bench.models import Document
from memory_book.token_budget import TokenCounter
from memory_bench.memory import ai_memory_book_passage as prior
DATA=get_dataset('legalbench-rag')
DOCS=DATA.load_documents('mini')
QUERIES=DATA.load_queries('mini')
ROOT=BASE/'legal-r3'
DIR=BASE/'agent-memory-benchmark/outputs/legalbench-rag/ai-memory-book-passage/_store/mini/all/document-directory.sqlite3'
DB=sqlite3.connect('file:'+str(DIR)+'?immutable=1',uri=True)
C=TokenCounter('cl100k_base')

def partition():
    path=ROOT/'split.json'
    if path.exists():return json.loads(path.read_text())
    groups=defaultdict(set)
    for q in QUERIES:groups[q.meta['group']].update(q.gold_ids)
    development=set()
    for group,ids in groups.items():
        order=sorted(ids,key=lambda x:hashlib.sha256(('round3/'+x).encode()).hexdigest())
        development.update(order[:max(2,len(order)//3)])
    part={'method':'Hash-sorted source documents within each group, seed round3. First third to development, rest final check. Corpus remains complete. Historical public dataset exposure disclosed.', 'dev_doc_ids':sorted(development),'dev_query_ids':[q.id for q in QUERIES if set(q.gold_ids)<=development],'test_query_ids':[q.id for q in QUERIES if not set(q.gold_ids)<=development]}
    path.write_text(json.dumps(part,indent=2)+'\n')
    print('SPLIT',hashlib.sha256(path.read_bytes()).hexdigest(),len(part['dev_query_ids']),len(part['test_query_ids']),flush=True)
    return part
PART=partition()

def run(module,tag,mode='dev'):
    subset=set(PART[('dev' if mode=='dev' else 'test')+'_query_ids']) if mode!='all' else {q.id for q in QUERIES}
    qs=[q for q in QUERIES if q.id in subset]
    out=[];indexes={};groups=defaultdict(list);t=time.time()
    for i,q in enumerate(qs):
        s,p=module._parts(q.query)
        idx=module._route(DB,s,prior._project(q.user_id))
        if idx is None: hits=[]
        else:
            doc=DOCS[idx-1]
            if idx not in indexes:indexes[idx]=module._index(doc.content,C)
            windows=module._windows(doc.content,indexes[idx],p,5,4096,C)
            hits=[Document(doc.id,doc.content[a:b]) for a,b in windows]
        assert C.count('\n\n'.join(h.content for h in hits))<=4096
        correct,_,score=DATA.score_retrieval(q,hits)
        groups[q.meta['group']].append(score)
        out.append(dict(id=q.id,score=score,group=q.meta['group'],correct=correct,route=idx,spans=windows if idx else [],tokens=C.count('\n\n'.join(h.content for h in hits))))
    result=dict(tag=tag,mode=mode,n=len(qs),score=statistics.mean(x['score'] for x in out),groups={g:dict(n=len(v),score=statistics.mean(v))for g,v in groups.items()},seconds=time.time()-t)
    print(json.dumps(result),flush=True)
    (ROOT/(tag+'-'+mode+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    (ROOT/(tag+'-'+mode+'.jsonl.gz')).write_bytes(gzip.compress(('\n'.join(json.dumps(r)for r in out)+'\n').encode(),mtime=0))
    return out

if __name__=='__main__':
 import importlib
 m=prior if sys.argv[1]=='prior' else importlib.import_module(sys.argv[1])
 run(m,sys.argv[2],sys.argv[3] if len(sys.argv)>3 else 'dev')

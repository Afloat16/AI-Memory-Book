"""Source and route replay for one complete legal retrieval receipt stream.

Run in AMB's pinned environment. Give a receipt JSONL and a scored result
JSON(.gz). This is a consistency check, independent of fresh execution.
"""
from pathlib import Path
import json,sys,gzip,hashlib,sqlite3
from collections import defaultdict
import ai_memory_book_sections as provider
from memory_bench.dataset import get_dataset
from memory_bench.models import Document
from memory_bench.utils import count_tokens
from memory_book.token_budget import TokenCounter


def audit(receipts_path,result_path):
    data=get_dataset('legalbench-rag')
    documents=data.load_documents('mini')
    queries=data.load_queries('mini')
    if len(documents)!=714 or len(queries)!=776:raise ValueError('input counts')
    result=json.loads(gzip.decompress(result_path.read_bytes())if result_path.suffix=='.gz'else result_path.read_bytes())
    assert result['total_queries']==776 and result['ingested_docs']==714
    assert result['category'] is None and result['oracle'] is False
    assert result['mode']=='retrieval' and result['answer_llm'] is None and result['judge_llm'] is None
    assert [r['query_id']for r in result['results']]==[q.id for q in queries]
    counter=TokenCounter('cl100k_base');db=sqlite3.connect(':memory:')
    db.execute("CREATE VIRTUAL TABLE works USING fts5(heading,body,scope UNINDEXED,tokenize='unicode61')")
    db.executemany('INSERT INTO works VALUES (?,?,?)',((d.content[:4096],d.content,provider._project(d.user_id))for d in documents))
    report=[];last=None;max_tokens=0
    with receipts_path.open()as stream:
        for query,scored in zip(queries,result['results'],strict=True):
            call=json.loads(next(stream));raw=call['provider_raw']
            assert call['query']==query.query and call['user_id']==query.user_id
            assert call['k']==5 and call['filters']=={'max_tokens':4096}
            source,question=provider._parts(query.query)
            assert raw['passage_query']==question and raw['adapter_version']=='session-sections-v1'
            row=provider._route(db,source,provider._project(query.user_id))
            selected=raw['selected_source_spans'];returned=call['documents']
            assert len(selected)==len(returned)<=5
            if row is None:
                assert not selected and raw['session']is None and raw['project']is None
            else:
                doc=documents[row-1]
                assert doc.user_id==query.user_id
                assert raw['session']==f'document-{row-1:012d}' and raw['project']==provider._project(str(row))
                if row!=last:index=provider._index(doc.content,counter);last=row
                expected=provider._windows(doc.content,index,question,5,4096,counter)
                intervals=[]
                assert len(expected)==len(selected)
                for item,body,(left,right) in zip(selected,returned,expected,strict=True):
                    assert item['spans']==[[left,right]]
                    assert type(left)is int and type(right)is int and 0<=left<right<=len(doc.content)
                    assert not any(a<right and left<b for a,b in intervals)
                    intervals.append((left,right))
                    assert item['document_id']==body['id']==doc.id
                    assert body['source_ids']==[doc.id] and body['user_id']==query.user_id
                    assert body['content']==doc.content[left:right]
            tokens=count_tokens('\n\n'.join(h['content']for h in returned))
            assert tokens<=4096;max_tokens=max(tokens,max_tokens)
            passed,reason,score=data.score_retrieval(query,[Document(**d)for d in returned])
            assert scored['correct']==passed and scored['score']==score
            assert scored['judge_reason']==reason and scored['meta']==query.meta
            context='\n\n'.join([f'## Retrieved memories ({len(returned)})']+[f'{i}. [{h["id"]}] ← {h["id"]}\n{h["content"]}'for i,h in enumerate(returned,1)])
            assert context==scored['context'] and count_tokens(context)==scored['context_tokens']
            report.append({'query_id':query.id,'correct':passed,'score':score,'sources':selected,'tokens':tokens})
        assert next(stream,None)is None
    assert result['correct']==sum(r['correct']for r in report)
    assert result['accuracy']==sum(r['score']for r in report)/len(report)
    encoded=''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n'for r in report).encode()
    return dict(questions=len(report),correct=result['correct'],score=result['accuracy'],max_tokens=max_tokens,receipt_sha256=hashlib.sha256(encoded).hexdigest())

if __name__=='__main__':
 print(json.dumps(audit(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))

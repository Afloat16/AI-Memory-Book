"""Verify every original document was persisted in its own native session."""
from pathlib import Path
import hashlib
import json
import sqlite3
from memory_bench.dataset import get_dataset
from memory_bench.memory.ai_memory_book import _memory_book_class,_project

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
STORE=BASE/'agent-memory-benchmark/outputs/legalbench-rag/ai-memory-book-sections/_store/mini/all'

def main():
    docs=get_dataset('legalbench-rag').load_documents('mini')
    mapping=json.loads((STORE/'ai-memory-book-sources.json').read_text())
    assert len(mapping)==len(docs)==714
    proofs=[]
    with _memory_book_class()(STORE/'ai-memory-book.sqlite3')as book:
        for index,(doc,entry)in enumerate(zip(docs,mapping,strict=True)):
            project=_project(str(index+1));session=f'document-{index:012d}'
            assert entry=={'project':project,'session':session,'document_id':doc.id,'user_id':str(index+1)}
            stored=book.get_session(project,session)['messages']
            assert len(stored)==1 and stored[0]['role']=='user'
            assert stored[0]['content']==doc.content
            proofs.append({'document_id':doc.id,'project':project,'session':session,
                           'content_sha256':hashlib.sha256(doc.content.encode()).hexdigest()})
    with sqlite3.connect('file:'+str(STORE/'document-directory.sqlite3')+'?mode=ro',uri=True)as db:
        for index,(doc,row)in enumerate(zip(docs,db.execute('SELECT rowid,heading,body,scope FROM works ORDER BY rowid'),strict=True),1):
            assert row==(index,doc.content[:4096],doc.content,_project(doc.user_id))
    encoded=''.join(json.dumps(row,sort_keys=True,ensure_ascii=False)+'\n'for row in proofs).encode()
    report={'documents':len(docs),'native_sessions_equal_originals':True,'directory_equals_originals':True,
            'document_content_receipt_sha256':hashlib.sha256(encoded).hexdigest(),
            'native_sqlite_sha256':hashlib.file_digest((STORE/'ai-memory-book.sqlite3').open('rb'),'sha256').hexdigest(),
            'directory_sqlite_sha256':hashlib.file_digest((STORE/'document-directory.sqlite3').open('rb'),'sha256').hexdigest()}
    (ROOT/'full-store-content-receipts.jsonl').write_bytes(encoded)
    (ROOT/'full-store-audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()

from pathlib import Path
import tempfile,hashlib,json
from memory_bench.memory.ai_memory_book import AIMemoryBookProvider
from memory_bench.memory.ai_memory_book_tagged import AIMemoryBookTaggedProvider
from memory_bench.models import Document
from benchmarks.amb_subject_provider import AIMemoryBookSubjectProvider
p=Path(__file__).parent
data=json.loads((p/'cases.json').read_text())
summary={}
for cls in [AIMemoryBookProvider,AIMemoryBookTaggedProvider,AIMemoryBookSubjectProvider]:
    with tempfile.TemporaryDirectory() as d:
        obj=cls()
        obj.prepare(Path(d))
        obj.ingest([Document(i,content,'u',tags=['scope:studio']) for i,content in data['documents']])
        rows=[]
        for name,expected in data['queries']:
            flt={'none':['state:historical','state:open_question'],'any':[['scope:studio']],
                 'narrow_any':[{'tags':['name:'+name],'resolve':'exact'}]}
            if min(map(len,name.split()))>=4:
                flt['narrow_any'].append({'tags':['name:'+name],'resolve':'fuzzy'})
            hits,raw=obj.retrieve(name+' atelier planning',10,'u',filters=flt if obj.supports_filters else None)
            received=[h.id for h in hits]
            rows.append(dict(name=name,expected=expected,received=received))
        summary[obj.variant]=dict(exact=sum(r['expected']==r['received'] for r in rows),
            required=sum(len(set(r['expected'])&set(r['received'])) for r in rows),
            extra=sum(len(set(r['received'])-set(r['expected'])) for r in rows),rows=rows)
before,after=summary['tagged'],summary['subject']
summary['adopt']=(after['exact']>before['exact'] and after['required']>before['required']
  and after['extra']<=before['extra'] and all((set(b['expected'])&set(b['received']))<=set(a['received']) for a,b in zip(after['rows'],before['rows'])))
summary['sha256']={str(src):hashlib.sha256(src.read_bytes()).hexdigest() for src in [Path('benchmarks/amb_subject_provider.py'),p/'cases.json',p/'compare.py']}
(p/'result.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps({k:{l:r for l,r in val.items() if l!='rows'} if isinstance(val,dict) else val for k,val in summary.items()}))

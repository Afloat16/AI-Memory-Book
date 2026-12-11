from pathlib import Path
import json,hashlib,datetime
root=Path(__file__).parent
names=['baseline','porter','section','anchor-h2-a0.95','anchor-h4-a0.95','anchor-h2-a1.1','anchor-h4-a1.1','density-0.05','density-0.15','density-0.4','adapted','scaled','packaged','packaged-cache-fix']
rows=[json.loads((root/(name+'-dev.json')).read_text())for name in names]
for row in rows:row.pop('seconds')
(root/'development-history.json').write_text(json.dumps(rows,indent=2)+'\n')
freeze=dict(created_at=datetime.datetime.now(datetime.UTC).isoformat(),provider='ai-memory-book-sections',core='856775d4e0d7fde81fb7ccc922b9922dff2cdd7f',input_freeze_sha256='4ddb94377276e89b3d788db558db1ddca6e4721204746b027bbd32f68b2cbac3',development_queries=267,check_queries=509,development_score=rows[-1]['score'],source_files={p:hashlib.sha256((root/p).read_bytes()).hexdigest()for p in ['ai_memory_book_sections.py','test_sections.py','audit_sections.py','split.json','development-history.json']},exposure='Prior public results available. Current development inspected only queries and labels for 267 fixed questions grouped by 23 source documents. All 714 documents may be indexed. No holdout results inspected before this freeze. This is an additional public-data check, not an unseen private test. Selected solely by development mean score, with six synthetic contracts. After initial freeze, fixed a cache eviction KeyError without changing ranking parameters or any development output.')
archive=root/'freeze-pre-cache-fix.json'
if not archive.exists():archive.write_bytes((root/'freeze.json').read_bytes())
(root/'freeze.json').write_text(json.dumps(freeze,indent=2)+'\n')
print(hashlib.sha256((root/'freeze.json').read_bytes()).hexdigest())

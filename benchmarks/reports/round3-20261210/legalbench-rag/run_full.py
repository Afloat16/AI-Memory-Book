"""Execute the unchanged AMB CLI once, with source hashes and disk monitoring."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import shutil
import signal
import subprocess
import time

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
AMB=BASE/'agent-memory-benchmark'
CORE=BASE/'core-native-856775d4'
OUTPUT=AMB/'outputs/legalbench-rag/ai-memory-book-sections'
EXPECTED='035bf2b0184c9ecc9d599a85ddda7e2c709264cd58add1650911a3cfb06ac4e4'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    assert not OUTPUT.exists(), 'Fresh output directory required'
    files=[ROOT/'ai_memory_book_sections.py',AMB/'src/memory_bench/memory/ai_memory_book_sections.py']
    assert all(sha(path)==EXPECTED for path in files), 'Frozen provider changed'
    assert shutil.disk_usage(BASE).free>1100*1024**2, 'At least 1100 MiB free required'
    command=[str(AMB/'.venv/bin/amb'),'run','--dataset','legalbench-rag','--split','mini',
             '--memory','ai-memory-book-sections','--name','ai-memory-book-sections',
             '--description','MemoryBook source sessions with scoped directory routing and section-aware Porter passage ranking. No model or filename indexing. Full fresh ingestion; 4096 joined cl100k tokens, at most five exact source spans.']
    env=os.environ.copy()
    env.update(MEMORY_BOOK_TEXT_BACKEND='native',AI_MEMORY_BOOK_REPO=str(CORE),
               AMB_KNOWLEDGE_CACHE=str(BASE/'benchmark-data/knowledge-cache'),PYTHONUNBUFFERED='1')
    pinned=files+[AMB/'src/memory_bench/dataset/knowledge.py',
                  AMB/'src/memory_bench/dataset/knowledge_data.py',
                  AMB/'src/memory_bench/memory/ai_memory_book.py',
                  AMB/'src/memory_bench/memory/ai_memory_book_routed.py',
                  AMB/'src/memory_bench/memory/ai_memory_book_passage.py',
                  CORE/'src/memory_book/__init__.py',
                  CORE/'src/memory_book/_native.cpython-312-x86_64-linux-gnu.so']
    provenance={'started_at':datetime.datetime.now(datetime.UTC).isoformat(),
                'command':command,'cwd':str(AMB),'core_commit':'856775d4e0d7fde81fb7ccc922b9922dff2cdd7f',
                'environment':{name:env[name]for name in ('MEMORY_BOOK_TEXT_BACKEND','AI_MEMORY_BOOK_REPO','AMB_KNOWLEDGE_CACHE')},
                'freeze_sha256':sha(ROOT/'freeze.json'),
                'sources':{str(p.relative_to(BASE)):sha(p) for p in pinned},
                'selection':'Frozen lexical selected on 267 development queries, before inspecting 509 check scores.',
                'fresh_output_absent':True}
    (ROOT/'full-run-provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
    started=time.monotonic()
    with (ROOT/'full.run.log').open('w')as log,(ROOT/'disk-watch.jsonl').open('w')as watch:
        process=subprocess.Popen(command,cwd=AMB,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        stopped_for_disk=False
        while process.poll()is None:
            free=shutil.disk_usage(BASE).free
            sizes={}
            for path in OUTPUT.rglob('*'):
                try:
                    if path.is_file():sizes[str(path.relative_to(OUTPUT))]=path.stat().st_size
                except FileNotFoundError:pass
            watch.write(json.dumps({'elapsed_seconds':round(time.monotonic()-started,2),'free_bytes':free,'output_files':sizes})+'\n')
            watch.flush()
            if free<120*1024**2:
                os.killpg(process.pid,signal.SIGINT)
                stopped_for_disk=True
                break
            time.sleep(5)
        try:code=process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGTERM)
            code=process.wait(timeout=15)
    provenance.update(finished_at=datetime.datetime.now(datetime.UTC).isoformat(),
                      elapsed_seconds=time.monotonic()-started,exit_code=code,stopped_for_disk=stopped_for_disk,
                      final_free_bytes=shutil.disk_usage(BASE).free,log_sha256=sha(ROOT/'full.run.log'))
    (ROOT/'full-run-provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
    print(json.dumps({key:provenance[key]for key in ('exit_code','stopped_for_disk','elapsed_seconds','final_free_bytes')}),flush=True)
    raise SystemExit(code)

if __name__=='__main__':main()

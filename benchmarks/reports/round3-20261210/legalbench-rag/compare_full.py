"""Summarize one frozen full run without altering its scorer or predictions."""
from pathlib import Path
import gzip
import hashlib
import json
import statistics

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
OUTPUT=BASE/'agent-memory-benchmark/outputs/legalbench-rag'

def read(path):
    content=path.read_bytes()
    return json.loads(gzip.decompress(content)if path.suffix=='.gz'else content)

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    selected_path=OUTPUT/'ai-memory-book-sections/retrieval/mini.json'
    baseline_path=OUTPUT/'ai-memory-book-passage/retrieval/mini.json.gz'
    selected=read(selected_path);baseline=read(baseline_path)
    assert [r['query_id']for r in selected['results']]==[r['query_id']for r in baseline['results']]
    assert len(selected['results'])==776
    split=read(ROOT/'split.json')
    dev=set(split['dev_query_ids']);check=set(split['test_query_ids'])
    assert not dev&check and len(dev)==267 and len(check)==509
    final_dev={r['id']:r for r in map(json.loads,gzip.decompress((ROOT/'packaged-cache-fix-dev.jsonl.gz').read_bytes()).decode().splitlines())}
    for row in selected['results']:
        if row['query_id']in dev:assert row['score']==final_dev[row['query_id']]['score']
    paired=[]
    for old,new in zip(baseline['results'],selected['results'],strict=True):
        assert old['query']==new['query']
        paired.append({'query_id':new['query_id'],'partition':'development'if new['query_id']in dev else 'check',
                       'group':new['meta']['group'],'before':old['score'],'after':new['score'],
                       'change':new['score']-old['score'],'before_any_overlap':old['correct'],
                       'after_any_overlap':new['correct'],'exact_full_coverage':new['score']==1.0,
                       'baseline_reason':old['judge_reason'],'selected_reason':new['judge_reason']})
    def summary(rows):
        return {'questions':len(rows),'baseline_recall':statistics.mean(r['before']for r in rows),
                'selected_recall':statistics.mean(r['after']for r in rows),
                'change_percentage_points':100*statistics.mean(r['change']for r in rows),
                'improved':sum(r['change']>1e-12 for r in rows),'regressed':sum(r['change']< -1e-12 for r in rows),
                'unchanged':sum(abs(r['change'])<=1e-12 for r in rows),
                'baseline_any_overlap':sum(r['before_any_overlap']for r in rows),
                'selected_any_overlap':sum(r['after_any_overlap']for r in rows),
                'selected_full_coverage':sum(r['exact_full_coverage']for r in rows)}
    report={'baseline_provider':baseline['memory_provider'],'selected_provider':selected['memory_provider'],
            'official_score':selected['accuracy'],'official_metric':selected['score_type'],
            'score_definition':'Mean marked-character recall; correct counts any positive overlap.',
            'core_commit':'856775d4e0d7fde81fb7ccc922b9922dff2cdd7f',
            'provider_sha256':sha(ROOT/'ai_memory_book_sections.py'),
            'freeze_sha256':sha(ROOT/'freeze.json'),
            'input_files':{str(p.relative_to(BASE)):sha(p) for p in [baseline_path,selected_path,ROOT/'split.json']},
            'fresh_ingestion_ms':selected['ingestion_time_ms'],'ingested_documents':selected['ingested_docs'],
            'average_retrieve_ms':selected['avg_retrieve_time_ms'],
            'average_rendered_context_tokens':selected['avg_context_tokens'],
            'full':summary(paired),'development':summary([r for r in paired if r['partition']=='development']),
            'check':summary([r for r in paired if r['partition']=='check']),
            'groups':{},'regressions':[r for r in paired if r['change']< -1e-12],
            'exposure':'Frozen source selected on development before this check. Historical public complete results were already available; this is a public-document check, not a private unseen evaluation.'}
    for group in sorted({r['group']for r in paired}):
        rows=[r for r in paired if r['group']==group]
        report['groups'][group]={'full':summary(rows),
                                'development':summary([r for r in rows if r['partition']=='development']),
                                'check':summary([r for r in rows if r['partition']=='check'])}
    (ROOT/'full-comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    (ROOT/'full-paired.jsonl.gz').write_bytes(gzip.compress(('\n'.join(json.dumps(r)for r in paired)+'\n').encode(),mtime=0))
    failures=[r for r in paired if r['after']<1.0]
    (ROOT/'full-incomplete-coverage.jsonl.gz').write_bytes(gzip.compress(('\n'.join(json.dumps(r)for r in failures)+'\n').encode(),mtime=0))
    print(json.dumps({key:report[key]for key in ('official_score','full','development','check','groups')},indent=2))

if __name__=='__main__':main()

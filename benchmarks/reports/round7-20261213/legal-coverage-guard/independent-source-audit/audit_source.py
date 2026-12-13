"""Read-only independent reconstruction of saved development anchor receipts.

Loads original documents/questions but never calls retrieval/window selection,
the guard implementation, score_retrieval, or model inference.
"""
from collections import Counter,defaultdict
from datetime import datetime,timezone
import gzip,hashlib,json,os,re,statistics
from pathlib import Path

HERE=Path(__file__).resolve().parent
GUARD=HERE.parent
ROOT=GUARD.parents[3]
from benchmarks import amb_sections_v2_provider as v2
from memory_bench.dataset import get_dataset
from memory_book.token_budget import TokenCounter

NUMBER=re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?:%)?(?!\w)")

def require(ok,why):
    if not ok:raise ValueError(why)

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def rows(p):return [json.loads(x) for x in gzip.decompress(p.read_bytes()).splitlines()]
def inside(a,b,spans):return any(left<=a and b<=right for left,right in spans)

def original_anchors(text,question,spans):
    wanted=set(v2._words(question));numbers=set(NUMBER.findall(question));out=[]
    # Reuse only pinned lexical normalization, not guard matching/containment.
    for m in v2.baseline._WORD.finditer(text):
        if not inside(m.start(),m.end(),spans):continue
        for term in sorted(set(v2._words(m.group()))&wanted):
            out.append({"start":m.start(),"end":m.end(),"kind":"query_term","value":term})
    for m in NUMBER.finditer(text):
        if m.group() in numbers and inside(m.start(),m.end(),spans):
            out.append({"start":m.start(),"end":m.end(),"kind":"query_number","value":m.group()})
    out.sort(key=lambda x:(x['start'],x['end'],x['kind'],x['value']))
    return out,sorted(wanted),sorted(numbers)

def removed_chars(before,after):
    removed=0
    for a,b in before:
        segments=[(a,b)]
        for c,d in after:
            revised=[]
            for x,y in segments:
                if d<=x or c>=y:revised.append((x,y))
                else:
                    if x<c:revised.append((x,c))
                    if d<y:revised.append((d,y))
            segments=revised
        removed+=sum(y-x for x,y in segments)
    return removed

def main():
    plan=load(GUARD/'plan.json');summary=load(GUARD/'development/summary.json')
    require(summary['plan_sha256']==sha(GUARD/'plan.json'),'Plan/result identity changed')
    checked={}
    for rel,digest in {**plan['source_hashes'],**plan['evidence_hashes']}.items():
        require(sha(ROOT/rel)==digest,'Frozen project source/evidence changed: '+rel);checked[rel]=digest
    dataset=get_dataset('legalbench-rag')
    documents=dataset.load_documents('mini');queries=dataset.load_queries('mini')
    require(len(documents)==714 and len(queries)==776,'Original population changed')
    require(all(d.filename==d.id+'.txt' for d in documents),'Non-neutral filenames')
    originals={x['document_id']:x['content_sha256'] for x in map(json.loads,(ROOT/'benchmarks/reports/round4-20261211/legalbench-rag/hosted-v2/store-audit/full-store-content-receipts.jsonl').read_text().splitlines())}
    require({d.id:hashlib.sha256(d.content.encode()).hexdigest() for d in documents}==originals,'Original source bytes changed')
    query_by_id={q.id:q for q in queries}
    baseline=rows(GUARD/'development/baseline/queries.jsonl.gz')
    historic=rows(ROOT/'benchmarks/reports/round4-20261211/legalbench-rag/aliases-development/queries.jsonl.gz')
    require(baseline==historic and len(baseline)==267,'Fresh baseline differs from historical v2 fields')
    counter=TokenCounter('cl100k_base')
    recomputed=[]
    for base in baseline:
        q=query_by_id[base['id']]
        if base['route'] is None:recomputed.append(([],[],[]));continue
        doc=documents[base['route']-1]
        require(doc.user_id==q.user_id,'Cross-scope route in saved row')
        _,question=v2._parts(q.query)
        recomputed.append(original_anchors(doc.content,question,base['spans']))
    result={}
    for policy in plan['policies']:
        scored=rows(GUARD/f'development/{policy}/queries.jsonl.gz')
        receipts=rows(GUARD/f'development/{policy}/guard-decisions.jsonl.gz')
        require([r['id'] for r in scored]==[r['id'] for r in receipts]==[r['id'] for r in baseline],'Cohort/order changed')
        kinds=Counter();missing=Counter();reasons=Counter();groups=defaultdict(list);delta=[];losses=[]
        adopted=changed=final_missing=0
        for base,row,receipt,(expected,terms,numbers) in zip(baseline,scored,receipts,recomputed,strict=True):
            require(row['route']==receipt['route']==base['route'] and row['group']==base['group'],'Route/group changed')
            require(receipt['baseline_spans']==base['spans'],'Guard baseline changed')
            require(receipt['query_terms']==terms and receipt['query_numbers']==numbers,'Query normalization changed')
            stripped=[{k:a[k] for k in ('start','end','kind','value')} for a in receipt['query_anchor_occurrences']]
            require(stripped==expected,'Original-source anchor population differs')
            omitted=[a for a in expected if not inside(a['start'],a['end'],receipt['adaptive_spans'])]
            require(len(expected)==receipt['baseline_query_anchor_count'] and len(omitted)==receipt['omitted_anchor_count'],'Anchor counts differ')
            require(all(a['retained']==inside(a['start'],a['end'],receipt['adaptive_spans']) for a in receipt['query_anchor_occurrences']),'Retained flags differ')
            adopt=bool(expected) and not omitted
            reason=('fallback_no_route' if base['route'] is None else
                    'fallback_no_baseline_query_anchors' if not expected else
                    'fallback_missing_baseline_query_anchors' if omitted else
                    'adopt_all_baseline_query_anchors_preserved')
            require(receipt['adopted_adaptive']==adopt and receipt['reason']==reason,'Decision predicate differs')
            require(row['spans']==(receipt['adaptive_spans'] if adopt else base['spans']),'Output is not complete chosen allocation')
            final_missing+=sum(not inside(a['start'],a['end'],row['spans']) for a in expected)
            kinds.update(a['kind'] for a in expected);missing.update(a['kind'] for a in omitted);reasons[reason]+=1
            adopted+=adopt;changed+=row['spans']!=base['spans']
            require(len(row['spans'])<=5,'Saved output exceeds five excerpts')
            if row['route'] is not None:
                text=documents[row['route']-1].content
                require(all(type(a)is int and type(b)is int and 0<=a<b<=len(text) for a,b in row['spans']),'Invalid source slice')
                ordered=sorted(row['spans'])
                require(all(b<=c for (_,b),(c,_) in zip(ordered,ordered[1:])),'Overlapping source slices')
                actual_tokens=counter.count('\n\n'.join(text[a:b] for a,b in row['spans']))
                require(actual_tokens==row['tokens'] and actual_tokens<=4096,'Actual joined source budget differs')
            groups[row['group']].append(row['score']);difference=row['score']-base['score'];delta.append(difference)
            if difference < -1e-12:
                losses.append({'id':row['id'],'group':row['group'],'before':base['score'],'after':row['score'],
                    'delta':difference,'adopted':adopt,'omitted_protected_anchors':len(omitted),
                    'baseline_characters_removed':removed_chars(base['spans'],row['spans']),
                    'explanation_limit':'All protected query occurrences survive; score decrease is a stored outcome. Query-anchor preservation is not full evidence-span preservation.'})
        group_scores={g:statistics.mean(x) for g,x in groups.items()};mean=statistics.mean(r['score'] for r in scored)
        require(mean==summary['results'][policy]['score'] and all(v==summary['results'][policy]['groups'][g]['score'] for g,v in group_scores.items()),'Recorded means differ')
        regressed=[g for g,v in group_scores.items() if v<summary['results']['baseline']['groups'][g]['score']-1e-12]
        require(set(groups)=={'privacy_qa','contractnli','maud','cuad'},'Incomplete four-group gate')
        paired={'wins':sum(d>1e-12 for d in delta),'losses':sum(d< -1e-12 for d in delta),'ties':sum(abs(d)<=1e-12 for d in delta),'mean_delta':statistics.mean(delta)}
        require(paired==summary['results'][policy]['paired_vs_v2'],'Paired accounting differs')
        require(final_missing==0,'Final output omits protected source occurrence')
        result[policy]={'queries':267,'mean':mean,'groups':group_scores,'paired':paired,'losses':losses,
            'regressed_groups':regressed,'eligible':mean>summary['results']['baseline']['score']+1e-12 and not regressed,
            'source_verified_anchors':dict(kinds),'adaptive_missing_anchors':dict(missing),'final_missing_anchors':final_missing,
            'adopted':adopted,'changed_span_lists':changed,'reasons':dict(reasons),
            'score_rows_sha256':sha(GUARD/f'development/{policy}/queries.jsonl.gz'),
            'guard_receipts_sha256':sha(GUARD/f'development/{policy}/guard-decisions.jsonl.gz')}
    chosen=min((name for name,r in result.items() if r['eligible']),key=lambda name:(-result[name]['mean'],plan['policies'].index(name)),default=None)
    require(chosen==summary['selected_policy']=='guard-frontload-150','Frozen four-group selection differs')
    out={'schema':1,'status':'PASS_INDEPENDENT_SOURCE_ANCHOR_AND_DEVELOPMENT_AUDIT',
        'observed_at_utc':datetime.now(timezone.utc).isoformat(),'auditor_source_sha256':sha(Path(__file__)),
        'plan_sha256':sha(GUARD/'plan.json'),'summary_sha256':sha(GUARD/'development/summary.json'),
        'source_and_evidence_pins':checked,'original_documents_verified':714,'loaded_queries':776,'audited_saved_development_rows':267,
        'baseline_all_fields_exact':True,'baseline_rows_sha256':sha(GUARD/'development/baseline/queries.jsonl.gz'),
        'reconstructed_selected_policy':chosen,'records':result,
        'source_review':{'anchors':'Complete original-source word/number matches filtered by full containment; no clipped-slice anchor creation.',
          'routing':'No IDs, categories, gold, answers or filenames enter coverage_guard/windows/allocation. IDs and group fields are attached after selection for audit and aggregation.',
          'budget':'Choose complete adaptive or exact baseline span list, never a union; independently checked original source boundaries, nonoverlap and actual joined cl100k token counts.',
          'limitations':['All267 are exposed post-diagnostic development, not independent validation.','Numeric anchors are zero in this cohort; only synthetic contracts cover them.','Protecting query-word occurrences does not preserve every relevant source character; eight selected-policy loss rows remain.','Source-ranker replay does not establish fresh persisted-provider/store correctness.']},
        'retrieval_calls':0,'window_selection_calls':0,'guard_calls':0,'official_scoring_calls':0,'model_inference_calls':0,
        'full_validation_review':'Full plan/source preparation is reviewed separately; no full result or publication approval implied.'}
    with (HERE/'audit.json').open('x') as f:json.dump(out,f,indent=2,ensure_ascii=False);f.write('\n')
    print(json.dumps({'status':out['status'],'selected':chosen,'anchors':result[chosen]['source_verified_anchors'],
                      'paired':result[chosen]['paired'],'audited_original_documents':714,'official_scoring_calls':0}))

if __name__=='__main__':main()

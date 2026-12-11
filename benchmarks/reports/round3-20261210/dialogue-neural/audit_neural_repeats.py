"""Audit three archived CI LoCoMo trials without changing scorer or retrieval.
Uses only frozen receipts; does not reproduce inference or source validation.
"""
import argparse, hashlib, json, math, statistics, zipfile
from pathlib import Path
from collections import Counter

EXPECTED = ('aed4c653be9a920133226926a1207952b664374b7ff9e89a05ffa3912aa5746e',
            '4e6f2d183da512ea231e5b7772c719c29f1fda81293e780d93d888f8db37e0da',
            '02ff51d6cf9cc9e21728488085e2aa503f53cc989202d6ec4e829ef262007a22')

def check(condition, message):
    if not condition:
        raise ValueError(message)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def metric(row):
    gold = set(row['relevantIds']); got = set(row['retrievedIds'][:10])
    check(bool(gold), 'unscorable row')
    return (int(bool(gold & got)), len(gold & got)/len(gold), int(gold <= got))

def aggregate(rows):
    scores = [metric(row) for row in rows if row['relevantIds']]
    return dict(zip(('hitRate', 'evidenceRecall', 'allEvidenceRecall'), map(statistics.mean, zip(*scores))))

def close(a,b):
    return math.isclose(a,b,rel_tol=0,abs_tol=1e-12)

def run(paths):
    check(len(paths)==3, 'exactly three trials required')
    trials=[]; previous=[]; source=None; source_hashes=None
    for idx, path in enumerate(paths):
        zip_hash=digest(path.read_bytes()); check(zip_hash==EXPECTED[idx], 'unexpected ZIP digest')
        with zipfile.ZipFile(path) as z:
            check(z.testzip() is None,'bad ZIP')
            check(set(z.namelist())=={'measurement.json','independent-comparison.json','baseline-questions-1.jsonl','neural-questions-1.jsonl'},'unexpected ZIP entries')
            m=json.loads(z.read('measurement.json')); audit=json.loads(z.read('independent-comparison.json'))
            check(m['k']==10 and m['submittedQuestions']==1986 and audit['submittedQuestions']==1986,'wrong run shape')
            check(all(x['all1986InputsAndSourceSlotsVerified'] for x in audit['checks']), 'source audit failed')
            if source_hashes is None: source_hashes=m['sha256']
            check(m['sha256']==source_hashes,'source drift')
            rows={v:[json.loads(line) for line in z.read(v+'-questions-1.jsonl').splitlines()] for v in ('baseline','neural')}
            for v, rr in rows.items():
                check(len(rr)==1986 and len({r['questionId'] for r in rr})==1986,'incomplete or duplicate questions')
                check(sum(bool(r['relevantIds']) for r in rr)==1982,'wrong scoreable denominator')
                check(all(len(r['retrievedIds'])<=10 and len(set(r['retrievedIds']))==len(r['retrievedIds']) for r in rr),'invalid K or duplicates')
                sources=[(r['questionId'],r['category'],r['relevantIds']) for r in rr]
                if source is None: source=sources
                check(sources==source,'question order/source drift')
                a=aggregate(rr)
                check(all(close(val,m[v][0]['at10'][k]) for k,val in a.items()),'metric mismatch')
                check(all(close(val,audit['comparison']['all'][v][k]) for k,val in a.items()),'audit mismatch')
            b,n=rows['baseline'],rows['neural']; losses={}; gains={}; buckets={}
            for bb,nn in zip(b,n):
                if not bb['relevantIds']: continue
                bm,nm=metric(bb),metric(nn)
                key=bb['questionId']; group=bb['category']
                for j,k in enumerate(('hit','recall','all')):
                    if nm[j]<bm[j]: losses.setdefault(k,[]).append(key)
                    if nm[j]>bm[j]: gains.setdefault(k,[]).append(key)
                buckets.setdefault(group,{'baseline':[],'neural':[]})
                buckets[group]['baseline'].append(bb); buckets[group]['neural'].append(nn)
            ranks={v:[r['retrievedIds'] for r in rr] for v,rr in rows.items()}
            previous.append(ranks)
            trials.append({'trial':idx+1,'artifactZipSha256':zip_hash,'fileSha256':{x:digest(z.read(x)) for x in z.namelist()},'hardware':m['hardware'],'runtime':m['runtime'],'seconds':m['neural'][0]['seconds'],'rankSha256':{v:m[v][0]['orderedRanksSha256'] for v in rows},'at10':{v:aggregate(rr) for v,rr in rows.items()},'categoryMetrics':{g:{'questions':len(vv['baseline']),**{v:aggregate(rr) for v,rr in vv.items()}} for g,vv in buckets.items()},'losses':losses,'gains':gains})
    comparisons=[]
    for i,j in ((0,1),(0,2),(1,2)):
        comparisons.append({'trials':[i+1,j+1],**{v:sum(a!=b for a,b in zip(previous[i][v],previous[j][v])) for v in ('baseline','neural')}})
    means={v:{k:{'mean':statistics.mean(t['at10'][v][k] for t in trials),'stddevPopulation':statistics.pstdev(t['at10'][v][k] for t in trials)} for k in trials[0]['at10'][v]} for v in ('baseline','neural')}
    return {'status':'CI replay receipts independently re-scored offline; not a new inference run or official ranking','sourceSha256':source_hashes,'trials':trials,'means':means,'pairwiseDifferentRankedLists':comparisons,'persistentLosses':{k:sorted(set.intersection(*(set(t['losses'].get(k,[])) for t in trials))) for k in ('hit','recall','all')}}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archives',type=Path,nargs=3);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    report=run(a.archives)
    with a.output.open('x') as f: json.dump(report,f,indent=2);f.write('\n')

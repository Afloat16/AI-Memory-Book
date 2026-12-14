"""Inspect target retention under original pair tokenization; no model/scorer."""
from __future__ import annotations
import argparse
from collections import Counter
import gzip
import hashlib
import importlib.metadata
import json
from pathlib import Path
from time import perf_counter

SOURCE_SHA="1a4292d7e4a419d84c4b3f3a5c120f7320e5efe5889024b1d2f70410cbfc31c8"
TOKENIZER_SHA="d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"

def require(ok,message):
    if not ok:raise ValueError(message)

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def dump(value):return (json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n").encode()

def token_counter(encoding,span):
    start,end=span
    return Counter((a,b,t) for t,(a,b),s,mask in
        zip(encoding.ids,encoding.offsets,encoding.sequence_ids,encoding.attention_mask)
        if s==1 and mask and b>a and b>start and a<end)

def stats(values):
    values=sorted(values)
    if not values:return {"count":0}
    def q(frac):return values[round(frac*(len(values)-1))]
    return {"count":len(values),"min":values[0],"p50":q(.5),"p90":q(.9),"p95":q(.95),"p99":q(.99),"max":values[-1]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--features",type=Path,required=True)
    parser.add_argument("--tokenizer",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    require(sha(a.source)==SOURCE_SHA and sha(a.tokenizer)==TOKENIZER_SHA,"Frozen source/tokenizer changed")
    require(not a.output.exists(),"Fresh diagnosis output required")
    from tokenizers import Tokenizer
    require(importlib.metadata.version("tokenizers")=="0.22.2","Frozen tokenizer version required")
    full=Tokenizer.from_file(str(a.tokenizer));full.no_truncation();full.no_padding()
    clipped=Tokenizer.from_file(str(a.tokenizer))
    clipped.enable_truncation(max_length=384,strategy="longest_first");clipped.enable_padding()
    sources=json.loads(a.source.read_bytes())
    require(len(sources)==525,"Full source-only file changed")
    features=[json.loads(line) for line in gzip.decompress(a.features.read_bytes()).splitlines()]
    require(len(features)==105 and [r["index"] for r in features]==sorted({r["index"] for r in features}),"Complete fixed development geometry required")
    all_rows=[];per_input=[];started=perf_counter()
    for record in features:
        index=record["index"];source=sources[index]
        require(set(source)=={"question","sessions"},"Non-source query fields")
        require(all(set(m)=={"speaker","text"} for s in source["sessions"] for m in s),"Non-source message fields")
        ordinals=[i for i,s in enumerate(source["sessions"]) if s]
        require(record["originalOrdinals"]==ordinals and record["sourceAudit"] is True,"Source geometry changed")
        f=record["features"];positions=f["positions"];baseline=f["baseline_count"]
        require(len(positions)<=80 and len(set(map(tuple,positions)))==len(positions),"Invalid candidate geometry")
        records=[]
        for block in (positions[:baseline],positions[baseline:]):
            pairs=[];spans=[]
            for si,ti in block:
                session=source["sessions"][ordinals[si]]
                require(0<=ti<len(session),"Candidate escaped original source")
                pieces=[];target_start=None;body_start=None;target_end=None
                for j in range(max(0,ti-1),min(len(session),ti+2)):
                    m=session[j];line=f"{m['speaker']}: {m['text']}"
                    start=sum(len(x)+1 for x in pieces)
                    if j==ti:
                        target_start=start;body_start=start+len(m["speaker"])+2;target_end=start+len(line)
                    pieces.append(line)
                context="\n".join(pieces)
                pairs.append((source["question"],context));spans.append(((target_start,target_end),(body_start,target_end),(ordinals[si],ti)))
            for offset in range(0,len(pairs),16):
                actual=clipped.encode_batch(pairs[offset:offset+16])
                uncut=full.encode_batch(pairs[offset:offset+16])
                for (question,context),before,after,(target,body,coordinate) in zip(pairs[offset:offset+16],uncut,actual,spans[offset:offset+16]):
                    original=token_counter(before,target);retained=token_counter(after,target)
                    original_body=token_counter(before,body);retained_body=token_counter(after,body)
                    original_n=sum(original.values());kept=sum((original&retained).values())
                    body_n=sum(original_body.values());body_kept=sum((original_body&retained_body).values())
                    full_context=sum(s==1 and m for s,m in zip(before.sequence_ids,before.attention_mask))
                    kept_context=sum(s==1 and m for s,m in zip(after.sequence_ids,after.attention_mask))
                    row={"index":index,"coordinate":coordinate,"fullPairTokens":sum(before.attention_mask),
                         "retainedPairTokens":sum(after.attention_mask),"contextTokens":full_context,
                         "retainedContextTokens":kept_context,"contextTruncated":kept_context<full_context,
                         "targetTokens":original_n,"retainedTargetTokens":kept,
                         "bodyTokens":body_n,"retainedBodyTokens":body_kept,
                         "targetEntirelyLost":original_n>0 and kept==0,
                         "targetPartlyLost":0<kept<original_n,
                         "bodyEntirelyLost":body_n>0 and body_kept==0,
                         "bodyPartlyLost":0<body_kept<body_n}
                    records.append(row)
        all_rows.extend(records)
        per_input.append({"index":index,"candidates":len(records),**{k:sum(r[k] for r in records) for k in
            ("contextTruncated","targetEntirelyLost","targetPartlyLost","bodyEntirelyLost","bodyPartlyLost")}})
    keys=("contextTruncated","targetEntirelyLost","targetPartlyLost","bodyEntirelyLost","bodyPartlyLost")
    aggregate={k:{"candidates":sum(r[k] for r in all_rows),"candidateFraction":sum(r[k] for r in all_rows)/len(all_rows),
                  "inputsAffected":sum(r[k]>0 for r in per_input),"inputFraction":sum(r[k]>0 for r in per_input)/105} for k in keys}
    counts={str(n):sum(r["targetEntirelyLost"]+r["targetPartlyLost"]==n for r in per_input)
            for n in sorted({r["targetEntirelyLost"]+r["targetPartlyLost"] for r in per_input})}
    trace=a.output.with_name("token-audit.jsonl.gz")
    require(not trace.exists(),"Fresh numeric trace required")
    with trace.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw,mode="wb",filename="",mtime=0,compresslevel=9) as zipped:
            for row in all_rows:zipped.write(dump(row))
    result={"schema":1,"scope":"Original 105 source-only development inputs and their complete observed candidate geometry; no evaluator opened",
            "inputs":105,"candidates":len(all_rows),"sourceOnlySha256":sha(a.source),"featuresSha256":sha(a.features),
            "tokenizerSha256":sha(a.tokenizer),"tokenizerVersion":"0.22.2","scriptSha256":sha(Path(__file__)),
            "settings":{"maxLength":384,"strategy":"longest_first","direction":"right","batchSize":16,
                        "context":"previous + target + next, joined by newline; original speaker prefixes"},
            "aggregate":aggregate,"distribution":{"fullContextTokens":stats([r["contextTokens"] for r in all_rows]),
              "targetTokens":stats([r["targetTokens"] for r in all_rows]),
              "targetRetainedFraction":stats([r["retainedTargetTokens"]/r["targetTokens"] for r in all_rows if r["targetTokens"]]),
              "lostTargetTokens":stats([r["targetTokens"]-r["retainedTargetTokens"] for r in all_rows]),
              "inputsByAffectedCandidateCount":counts},"perInput":per_input,
            "numericTraceSha256":sha(trace),"elapsedSeconds":perf_counter()-started,
            "rerankerInferenceCalls":0,"embeddingInferenceCalls":0,"evaluationFilesOpened":0,"qualityScoresComputed":0,
            "limit":"Token retention diagnoses visibility, not relevance, actual retrieval benefit, model saturation or semantic quality."}
    a.output.write_bytes(dump(result))
    print(json.dumps({"inputs":105,"candidates":len(all_rows),"aggregate":aggregate,"modelInferenceCalls":0},indent=2))

if __name__=="__main__":main()

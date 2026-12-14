/** Score complete historical trials using the untouched official metric module. */
import fs from "node:fs";
import path from "node:path";
import {createHash} from "node:crypto";
import {gunzipSync} from "node:zlib";
import {fileURLToPath,pathToFileURL} from "node:url";
const here=path.dirname(fileURLToPath(import.meta.url)),root=path.resolve(here,"../../..");
const [cache,out,mode]=process.argv.slice(2);
const sha=b=>createHash("sha256").update(b).digest("hex");
const read=p=>JSON.parse(fs.readFileSync(p));
const need=(v,m)=>{if(!v)throw Error(m)};
const write=(p,v)=>fs.writeFileSync(p,JSON.stringify(v,null,2)+"\n",{flag:"wx"});
const freezeRaw=fs.readFileSync(path.join(here,"full-freeze.json")),freeze=JSON.parse(freezeRaw),freezeSha=sha(freezeRaw);
const keys=["hitRate","evidenceRecall","allEvidenceRecall"];
const oldDir=path.join(root,"benchmarks/reports/round5-20261211/convomem-quality/full-regression");
const oldRaw=fs.readFileSync(path.join(oldDir,"trial-1/scored.json.gz"));
need(sha(oldRaw)===freeze.parentReferenceSha256,"Historical reference changed");
const old=JSON.parse(gunzipSync(oldRaw));
const oldSummaryRaw=fs.readFileSync(path.join(oldDir,"summary.json"));
need(freeze.parentSummarySha256==="d9065898e189fac37a02987b1f984e4f08e4c0ec683b1190a6f869e525beb51a"&&sha(oldSummaryRaw)==="d9065898e189fac37a02987b1f984e4f08e4c0ec683b1190a6f869e525beb51e","Historical summary changed (explicit receipt-pin correction)");
const oldSummary=JSON.parse(oldSummaryRaw);
need(oldSummary.allTrialRankingsIdentical===true,"Historical reference not identical");
const srcRaw=fs.readFileSync(path.join(cache,"source-only.json")),evalRaw=fs.readFileSync(path.join(cache,"evaluation-only.json"));
need(sha(srcRaw)===freeze.sourceOnlySha256&&sha(evalRaw)===freeze.evaluationOnlySha256,"Input pin mismatch");
need(sha(fs.readFileSync(path.join(cache,"source-manifest.json")))===freeze.sourceManifestSha256,"Source manifest mismatch");
const metric=path.join(cache,"official/scripts/lib/bench-metrics.ts");
need(sha(fs.readFileSync(metric))===freeze.scorerSha256,"Official scorer changed");
const {aggregateMetrics,evaluateQueryAtK}=await import(pathToFileURL(path.resolve(metric)));
const src=JSON.parse(srcRaw),gold=JSON.parse(evalRaw),prior=aggregateMetrics(old.perQuestion);
need(src.length===525&&gold.length===525&&old.perQuestion.length===525&&prior.at10.questionCount===387,"Population changed");
for(const k of keys)need(Math.abs(prior.at10[k]-freeze.priorAt10[k])<1e-12,"Historical primary metric changed");
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const nonreg=(a,b)=>keys.every(k=>a[k]>=b[k]-1e-12);
const better=(a,b)=>nonreg(a,b)&&keys.some(k=>a[k]>b[k]+1e-12);
function audit(trial){
 const dir=path.join(out,"trial-"+trial),start=read(path.join(dir,"started.json")),end=read(path.join(dir,"completion.json"));
 const raw=fs.readFileSync(path.join(dir,"retrieval.jsonl"));
 need(end.trial===trial&&end.inputQuestions===525&&end.freezeSha256===freezeSha&&end.sourceOnlySha256===freeze.sourceOnlySha256&&end.rawSha256===sha(raw)&&end.runtimeSha256===sha(fs.readFileSync(path.join(dir,"runtime.json"))),"Trial receipt identity invalid");
 for(const k of Object.keys(start))need(eq(start[k],end[k]),"Start/completion mismatch: "+k);
 const records=raw.toString("utf8").trimEnd().split("\n").map(JSON.parse);
 need(records.length===525,"Partial run cannot be scored");
 let messages=0,first5Historical=0,first5Control=0,allControlHistorical=0,indexMs=0,featureMs=0,controlSelectorMs=0,candidateTailSelectorMs=0;
 const control=[],candidate=[];
 records.forEach((r,i)=>{
   const s=src[i],g=gold[i],p=old.perQuestion[i],coords=[];
   s.sessions.forEach((session,si)=>session.forEach((_,ti)=>coords.push([si,ti])));
   const n=coords.length,cap=Math.min(10,Math.max(0,n-1));
   need(eq(coords,g.coordinates)&&g.sourceIds.length===n&&new Set(g.sourceIds).size===n,"Source ID mapping differs");
   need(p.questionId===g.questionId&&p.category===g.category&&eq(p.relevantIds,g.relevantIds),"Historical gold differs");
   need(r.index===i&&r.sourceMessages===n&&r.indexedMessages===n&&r.semanticSources===n&&r.sourceAudit===true&&r.effectiveCap===cap&&r.candidateCount<=Math.min(n,80),"Source coverage/cap differs");
   const map=new Map(coords.map((x,j)=>[JSON.stringify(x),g.sourceIds[j]]));
   const ids=xs=>{need(Array.isArray(xs)&&xs.length<=cap,"Cap exceeded");const ks=xs.map(x=>{need(Array.isArray(x)&&x.length===2&&x.every(Number.isInteger),"Invalid source coordinate");return JSON.stringify(x)});need(new Set(ks).size===ks.length&&ks.every(x=>map.has(x)),"Duplicate/escaped source");return ks.map(x=>map.get(x))};
   const ci=ids(r.controlCoordinates),ri=ids(r.coordinates);
   need(ci.length===ri.length,"Changed returned count");
   first5Historical+=Number(eq(ri.slice(0,5),p.retrievedIds.slice(0,5)));
   first5Control+=Number(eq(ri.slice(0,5),ci.slice(0,5)));
   allControlHistorical+=Number(eq(ci,p.retrievedIds));
   const base={questionId:g.questionId,category:g.category,relevantIds:g.relevantIds};
   control.push({...base,retrievedIds:ci});candidate.push({...base,retrievedIds:ri});
   for(const k of ["indexLatencyMs","featureLatencyMs","controlSelectorMs","candidateTailSelectorMs"])need(Number.isFinite(r[k])&&r[k]>=0,"Timing receipt invalid");
   messages+=n;indexMs+=r.indexLatencyMs;featureMs+=r.featureLatencyMs;controlSelectorMs+=r.controlSelectorMs;candidateTailSelectorMs+=r.candidateTailSelectorMs;
 });
 const a=aggregateMetrics(candidate),b=aggregateMetrics(control);
 need(messages===24696&&a.at10.questionCount===387&&b.at10.questionCount===387,"Denominator changed");
 function paired(ref){const totals=Object.fromEntries(keys.map(k=>[k,{wins:0,losses:0,ties:0}])),losses=[],wins=[];
   candidate.forEach((r,i)=>{if(!r.relevantIds.length)return;const x=evaluateQueryAtK(r.relevantIds,r.retrievedIds,10),y=evaluateQueryAtK(r.relevantIds,ref[i].retrievedIds,10);let delta={};for(const k of keys){delta[k]=x[k]-y[k];totals[k][delta[k]>0?"wins":delta[k]<0?"losses":"ties"]++}const rec={questionId:r.questionId,category:r.category,relevantIds:r.relevantIds,referenceIds:ref[i].retrievedIds,candidateIds:r.retrievedIds,delta};if(keys.some(k=>delta[k]<0))losses.push(rec);if(keys.some(k=>delta[k]>0))wins.push(rec)});
   return {totals,losses,wins};
 }
 const historical=paired(old.perQuestion),fresh=paired(control);
 const gatePassed=better(a.at10,prior.at10)&&nonreg(a.at10,b.at10)&&first5Historical===525&&first5Control===525;
 const audit={trial,freezeSha256:freezeSha,sourceCommit:end.sourceCommit,executionId:end.executionId,rawSha256:sha(raw),gatePassed,first5Historical,first5Control,allControlHistorical,inputQuestions:525,scoreableQuestions:387,sourceMessages:messages,at10:a.at10,at5:a.at5,controlAt10:b.at10,priorAt10:prior.at10,pairedHistorical:historical.totals,pairedFresh:fresh.totals,timing:{durationMs:end.durationMs,indexMs,featureMs,controlSelectorMs,candidateTailSelectorMs,modelLoadMs:end.modelLoadMs,endToEndLatencyComparable:false}};
 write(path.join(dir,"scored.json"),{candidate:a,control:b,pairedHistorical:historical,pairedFresh:fresh});write(path.join(dir,"audit.json"),audit);
 console.log(JSON.stringify(audit));return audit;
}
if(mode==="summary"){
 const first=read(path.join(out,"trial-1/audit.json")),n=first.gatePassed?3:1,rows=Array.from({length:n},(_,i)=>read(path.join(out,"trial-"+(i+1)+"/audit.json")));
 need(new Set(rows.map(r=>r.executionId)).size===n&&rows.every(r=>r.freezeSha256===freezeSha&&r.sourceCommit===first.sourceCommit),"Not distinct fixed trials");
 const stats={};for(const k of keys){const v=rows.map(r=>r.at10[k]),mean=v.reduce((x,y)=>x+y,0)/n;stats[k]={mean,sampleSD:n===3?Math.sqrt(v.reduce((x,y)=>x+(y-mean)**2,0)/(n-1)):null}}
 const report={status:n===3?"COMPLETE_THREE_HISTORICAL_TRIALS":"STOP_AFTER_FIRST_FULL_GATE_FAILURE",completedTrials:n,allGatesPassed:rows.every(r=>r.gatePassed),independentValidation:false,promotionAuthorized:false,stats,trials:rows};write(path.join(out,"summary.json"),report);console.log(JSON.stringify(report));
}else{const t=Number(mode);need([1,2,3].includes(t),"Invalid trial");if(t>1)need(read(path.join(out,"trial-1/audit.json")).gatePassed,"First gate failed");audit(t)}

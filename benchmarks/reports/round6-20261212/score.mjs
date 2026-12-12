/** Original pinned official scoring, separated from the source-only selector. */
import fs from "node:fs";
import path from "node:path";
import {createHash} from "node:crypto";
import {gunzipSync} from "node:zlib";
import {fileURLToPath,pathToFileURL} from "node:url";
const here=path.dirname(fileURLToPath(import.meta.url));
const root=path.resolve(here,"../../..");
const old=path.join(root,"benchmarks/reports/round5-20261211/convomem-quality");
function requireThat(v,m){if(!v)throw new Error(m);}
const raw=p=>fs.readFileSync(p);
const sha=p=>createHash("sha256").update(raw(p)).digest("hex");
const read=p=>JSON.parse(raw(p));
const write=(p,v)=>fs.writeFileSync(p,JSON.stringify(v,null,2)+"\n",{flag:"wx"});
requireThat(process.argv.length===6,"Usage: node score.mjs CACHE RANKINGS OFFICIAL_SCORER OUTPUT");
const [cache,ranksFile,metricFile,out]=process.argv.slice(2).map(p=>path.resolve(p));
const planFile=path.join(here,"plan.json"),plan=read(planFile),pins=plan.inputs;
requireThat(sha(metricFile)===pins.scorerSha256,"Official scorer changed");
requireThat(sha(path.join(cache,"source-manifest.json"))===pins.sourceManifestSha256,"Input manifest changed");
requireThat(sha(path.join(cache,"source-only.json"))===pins.sourceOnlySha256,"Source input changed");
requireThat(sha(path.join(cache,"evaluation-only.json"))===pins.evaluationOnlySha256,"Evaluator input changed");
const {aggregateMetrics,evaluateQueryAtK}=await import(pathToFileURL(metricFile));
const sources=read(path.join(cache,"source-only.json")),evaluation=read(path.join(cache,"evaluation-only.json"));
const ranks=read(ranksFile),freeze=read(path.join(old,"development-freeze.json")),indices=freeze.developmentIndices;
requireThat(sha(path.join(old,"development-freeze.json"))===pins.featureFreezeSha256,"Historical freeze changed");
requireThat(ranks.planSha256===sha(planFile)&&ranks.featureSha256===pins.featureSha256&&ranks.sourceOnlySha256===pins.sourceOnlySha256&&ranks.modelInferenceCalls===0,"Ranking identities changed");
requireThat(sources.length===pins.full&&evaluation.length===pins.full&&indices.length===pins.development&&ranks.inputQuestions===pins.development,"Population changed");
requireThat(JSON.stringify(Object.keys(ranks.candidates))===JSON.stringify(plan.policies),"Candidate set or order changed");
const archive=JSON.parse(gunzipSync(raw(path.join(old,"development-scored/mix025-protected5.json.gz"))));
const primary=["hitRate","evidenceRecall","allEvidenceRecall"];
let controlRows,controlScore;
const reports=[];
fs.mkdirSync(out,{recursive:false});
for(const name of plan.policies){
  const records=ranks.candidates[name];
  requireThat(records.length===indices.length&&records.every((r,i)=>r.index===indices[i]),"Candidate population changed");
  let messages=0;
  const rows=records.map((r,i)=>{
    const e=evaluation[indices[i]],s=sources[indices[i]],coords=[];
    s.sessions.forEach((session,si)=>session.forEach((_,ti)=>coords.push([si,ti])));
    requireThat(JSON.stringify(coords)===JSON.stringify(e.coordinates),"Official coordinate map changed");
    requireThat(e.sourceIds.length===coords.length&&new Set(e.sourceIds).size===coords.length,"Source-ID map invalid");
    const count=coords.length,cap=Math.min(10,Math.max(0,count-1)),mapping=new Map(coords.map((p,j)=>[JSON.stringify(p),e.sourceIds[j]]));
    const keys=r.coordinates.map(p=>{
      requireThat(Array.isArray(p)&&p.length===2&&p.every(Number.isInteger),"Bad coordinate");
      return JSON.stringify(p);
    });
    requireThat(r.sourceMessages===count&&r.effectiveCap===cap&&keys.length<=cap&&new Set(keys).size===keys.length&&keys.every(k=>mapping.has(k)),"Source/cap contract changed");
    messages+=count;
    return {questionId:e.questionId,category:e.category,relevantIds:e.relevantIds,retrievedIds:keys.map(k=>mapping.get(k))};
  });
  const score=aggregateMetrics(rows);
  requireThat(messages===pins.developmentMessages&&score.perQuestion.length===pins.development&&score.at10.questionCount===pins.developmentScoreable,"Scoring population changed");
  if(name==="control"){
    requireThat(JSON.stringify(score)===JSON.stringify(archive.officialScore),"Original scorer control parity failed");
    controlRows=rows;controlScore=score;
  }
  const losses=[],wins=[],paired=Object.fromEntries(primary.map(k=>[k,{wins:0,losses:0,ties:0}]));
  rows.forEach((r,i)=>{
    const b=controlRows[i];
    requireThat(JSON.stringify(r.retrievedIds.slice(0,5))===JSON.stringify(b.retrievedIds.slice(0,5))&&r.retrievedIds.length===b.retrievedIds.length,"Protected prefix/cap changed");
    if(!r.relevantIds.length)return;
    const a=evaluateQueryAtK(r.relevantIds,r.retrievedIds,10),c=evaluateQueryAtK(b.relevantIds,b.retrievedIds,10);
    for(const k of primary)paired[k][a[k]>c[k]?"wins":a[k]<c[k]?"losses":"ties"]++;
    const diff=Object.fromEntries(primary.map(k=>[k,a[k]-c[k]]));
    const item={questionId:r.questionId,category:r.category,relevantIds:r.relevantIds,controlIds:b.retrievedIds,candidateIds:r.retrievedIds,delta:diff};
    if(primary.some(k=>diff[k]<0))losses.push(item);
    if(primary.some(k=>diff[k]>0))wins.push(item);
  });
  const gatePassed=name!=="control"&&primary.every(k=>score.at10[k]>=controlScore.at10[k]-1e-12)&&primary.some(k=>score.at10[k]>controlScore.at10[k]+1e-12);
  write(path.join(out,name+".json"),{name,officialScore:score,paired,losses,wins,gatePassed,latencyMeasured:false,sourceMessages:messages});
  reports.push({name,at10:score.at10,paired,gatePassed,lossCount:losses.length,winCount:wins.length});
}
const eligible=reports.filter(r=>r.gatePassed).sort((a,b)=>b.at10.allEvidenceRecall-a.at10.allEvidenceRecall||b.at10.evidenceRecall-a.at10.evidenceRecall||b.at10.hitRate-a.at10.hitRate||plan.policies.indexOf(a.name)-plan.policies.indexOf(b.name));
const summary={status:eligible.length?"DEVELOPMENT_ONLY_PASS":"ALL_CANDIDATES_REJECTED",selected:eligible[0]?.name??null,planSha256:sha(planFile),rankingSha256:sha(ranksFile),scorerSha256:sha(metricFile),inputQuestions:pins.development,scoreableQuestions:pins.developmentScoreable,sourceMessages:pins.developmentMessages,originalControlExactParity:true,allCandidates:reports,modelInferenceCalls:0,independentValidation:false,fullEvaluation:false,latencyMeasured:false};
write(path.join(out,"summary.json"),summary);
console.log(JSON.stringify(summary,null,2));

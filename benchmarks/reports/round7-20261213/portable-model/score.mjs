/** Independent pinned official scoring for the fixed three-export experiment. */
import fs from "node:fs";
import path from "node:path";
import {createHash} from "node:crypto";
import {gzipSync,gunzipSync} from "node:zlib";
import {fileURLToPath,pathToFileURL} from "node:url";
const here=path.dirname(fileURLToPath(import.meta.url));
const root=path.resolve(here,"../../../..");
const old=path.join(root,"benchmarks/reports/round5-20261211/convomem-quality");
const names=["control","u8u8","fp32"];
const primary=["hitRate","evidenceRecall","allEvidenceRecall"];
const raw=p=>fs.readFileSync(p);
const digest=b=>createHash("sha256").update(b).digest("hex");
const sha=p=>digest(raw(p));
const read=p=>JSON.parse(raw(p));
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function requireThat(v,m){if(!v)throw new Error(m);}
const write=(p,v)=>fs.writeFileSync(p,JSON.stringify(v,null,2)+"\n",{flag:"wx"});
const checkFinite=s=>["at5","at10"].every(depth=>primary.every(k=>Number.isFinite(s[depth]?.[k])));

export function fixedGate(candidate,control,historical){
  requireThat([candidate,control,historical].every(checkFinite),"Nonfinite gate score");
  const nonRegression=(a,b)=>primary.every(k=>a[k]>=b[k]-1e-12);
  const checks={at10VsFresh:nonRegression(candidate.at10,control.at10),
    at10VsHistorical:nonRegression(candidate.at10,historical.at10),
    at5VsFresh:nonRegression(candidate.at5,control.at5),
    at5VsHistorical:nonRegression(candidate.at5,historical.at5),
    strictAt10GainVsFresh:primary.some(k=>candidate.at10[k]>control.at10[k]+1e-12)};
  return {checks,passed:Object.values(checks).every(Boolean)};
}

export function selectedOrder(a,b){
  return b.at10.allEvidenceRecall-a.at10.allEvidenceRecall||
    b.at10.evidenceRecall-a.at10.evidenceRecall||b.at10.hitRate-a.at10.hitRate||
    a.modelBytes-b.modelBytes||names.indexOf(a.name)-names.indexOf(b.name);
}

export function validateCoordinates(receipt,source,evaluation){
  requireThat(same(Object.keys(source).sort(),["question","sessions"]),"Non-source query fields");
  requireThat(typeof source.question==="string"&&Array.isArray(source.sessions),"Invalid source input");
  const coordinates=[];
  source.sessions.forEach((session,si)=>{
    requireThat(Array.isArray(session),"Invalid source session");
    session.forEach((message,ti)=>{
      requireThat(same(Object.keys(message).sort(),["speaker","text"])&&
        typeof message.speaker==="string"&&typeof message.text==="string","Non-source message fields");
      coordinates.push([si,ti]);
    });
  });
  requireThat(same(coordinates,evaluation.coordinates),"Original evaluator coordinates changed");
  requireThat(evaluation.sourceIds.length===coordinates.length&&
    new Set(evaluation.sourceIds).size===coordinates.length,"Original source-ID bijection changed");
  const count=coordinates.length,cap=Math.min(10,Math.max(0,count-1));
  requireThat(receipt.sourceMessages===count&&receipt.effectiveCap===cap&&receipt.sourceAudit===true,
    "Source audit/count/cap changed");
  requireThat(Array.isArray(receipt.coordinates)&&receipt.coordinates.length<=cap,"Over-budget output");
  const mapping=new Map(coordinates.map((p,i)=>[JSON.stringify(p),evaluation.sourceIds[i]]));
  const keys=receipt.coordinates.map(p=>{
    requireThat(Array.isArray(p)&&p.length===2&&p.every(Number.isInteger),"Invalid output coordinate");
    return JSON.stringify(p);
  });
  requireThat(new Set(keys).size===keys.length&&keys.every(k=>mapping.has(k)),"Duplicate/cross-scope output");
  return {sourceMessages:count,row:{questionId:evaluation.questionId,category:evaluation.category,
    relevantIds:evaluation.relevantIds,retrievedIds:keys.map(k=>mapping.get(k))}};
}

function compareRows(rows,reference,evaluateQueryAtK){
  const paired=Object.fromEntries([5,10].map(k=>["at"+k,Object.fromEntries(primary.map(m=>[m,{wins:0,losses:0,ties:0}]))]));
  const changed=[],wins=[],losses=[];
  rows.forEach((row,i)=>{
    const previous=reference[i];
    requireThat(row.questionId===previous.questionId&&row.category===previous.category&&
      same(row.relevantIds,previous.relevantIds),"Historical/fresh question-gold identity changed");
    const item={index:i,questionId:row.questionId,category:row.category,relevantIds:row.relevantIds,
      referenceIds:previous.retrievedIds,candidateIds:row.retrievedIds,
      prefix5Changed:!same(row.retrievedIds.slice(0,5),previous.retrievedIds.slice(0,5)),delta:{}};
    if(!same(row.retrievedIds,previous.retrievedIds))changed.push(item);
    if(!row.relevantIds.length)return;
    for(const k of [5,10]){
      const a=evaluateQueryAtK(row.relevantIds,row.retrievedIds,k);
      const b=evaluateQueryAtK(previous.relevantIds,previous.retrievedIds,k);
      item.delta["at"+k]=Object.fromEntries(primary.map(m=>[m,a[m]-b[m]]));
      for(const m of primary)paired["at"+k][m][a[m]>b[m]?"wins":a[m]<b[m]?"losses":"ties"]++;
    }
    if(primary.some(k=>item.delta.at10[k]<0))losses.push(item);
    if(primary.some(k=>item.delta.at10[k]>0))wins.push(item);
  });
  return {paired,orderedRankingChanged:changed.length,
    firstFiveChanged:changed.filter(x=>x.prefix5Changed).length,changed,wins,losses};
}

export async function main(argv){
  requireThat(argv.length===5,"Usage: node score.mjs CACHE PLAN RANKINGS OFFICIAL_SCORER NEW_OUTPUT_DIRECTORY");
  const [cache,planFile,ranksFile,metricFile,out]=argv.map(p=>path.resolve(p));
  requireThat(!fs.existsSync(out),"Fresh scoring output directory required");
  const plan=read(planFile),pins=plan.inputs;
  requireThat(same(plan.models.map(m=>m.name),names),"Fixed export set/order changed");
  requireThat(pins.full===525&&pins.development===105&&pins.developmentScoreable===76&&
    pins.developmentMessages===4822,"Fixed population changed");
  requireThat(sha(metricFile)===pins.scorerSha256,"Official scorer changed");
  requireThat(sha(path.join(cache,"source-manifest.json"))===pins.sourceManifestSha256,"Source manifest changed");
  requireThat(sha(path.join(cache,"source-only.json"))===pins.sourceOnlySha256,"Source input changed");
  requireThat(sha(path.join(cache,"evaluation-only.json"))===pins.evaluationOnlySha256,"Evaluator input changed");
  requireThat(sha(path.join(old,"development-freeze.json"))===pins.featureFreezeSha256,"Original development freeze changed");
  const historicalFile=path.join(old,"development-scored/mix025-protected5.json.gz");
  requireThat(sha(historicalFile)===pins.historicalScoreSha256,"Historical best score changed");
  for(const [rel,hash] of Object.entries(plan.sourceHashes)){
    const f=path.resolve(root,rel);
    requireThat(f.startsWith(root+path.sep)&&sha(f)===hash,"Frozen source changed: "+rel);
  }
  const manifest=read(path.join(cache,"source-manifest.json"));
  for(const [rel,pin] of Object.entries(manifest.officialFiles)){
    const f=path.resolve(cache,"official",rel);
    requireThat(f.startsWith(path.join(cache,"official")+path.sep),"Official path escaped cache");
    requireThat(raw(f).length===pin.bytes&&sha(f)===pin.sha256,"Official helper/source changed: "+rel);
  }
  const ranks=read(ranksFile),complete=read(path.join(path.dirname(ranksFile),"completion.json"));
  const featuresFile=path.join(path.dirname(ranksFile),"features.jsonl.gz");
  requireThat(ranks.planSha256===sha(planFile)&&ranks.sourceOnlySha256===pins.sourceOnlySha256&&
    ranks.featuresSha256===sha(featuresFile)&&complete.rankingsSha256===sha(ranksFile)&&
    complete.featuresSha256===sha(featuresFile)&&complete.planSha256===sha(planFile)&&
    complete.executionId===ranks.executionId,"Execution/result identity changed");
  requireThat(ranks.perModelEndToEndLatencyMeasured===false,"Unmeasured model latency claim");
  const sources=read(path.join(cache,"source-only.json")),evaluation=read(path.join(cache,"evaluation-only.json"));
  const indices=read(path.join(old,"development-freeze.json")).developmentIndices;
  requireThat(sources.length===525&&evaluation.length===525&&indices.length===105&&
    ranks.inputQuestions===105&&same(complete.developmentIndices,indices),"Complete development population required");
  requireThat(same(Object.keys(ranks.candidates),names),"Ranking export set/order changed");
  const historical=JSON.parse(gunzipSync(raw(historicalFile))).officialScore;
  const {aggregateMetrics,evaluateQueryAtK}=await import(pathToFileURL(metricFile));
  requireThat(same(aggregateMetrics(historical.perQuestion),historical),"Historical official-score recomputation differs");
  const allRows={},allScores={};
  for(const name of names){
    const records=ranks.candidates[name];
    requireThat(records.length===105&&same(records.map(r=>r.index),indices),"Missing, repeated or reordered rows");
    let messages=0;
    const rows=records.map((record,i)=>{
      const validated=validateCoordinates(record,sources[indices[i]],evaluation[indices[i]]);
      messages+=validated.sourceMessages;
      return validated.row;
    });
    const score=aggregateMetrics(rows);
    requireThat(messages===4822&&score.perQuestion.length===105&&score.at10.questionCount===76&&
      rows.filter(r=>!r.relevantIds.length).length===29,"Source/scoring denominator changed");
    allRows[name]=rows;allScores[name]=score;
  }
  const reports=[];
  fs.mkdirSync(out,{recursive:false});
  for(const model of plan.models){
    const name=model.name,score=allScores[name];
    const fresh=compareRows(allRows[name],allRows.control,evaluateQueryAtK);
    const archived=compareRows(allRows[name],historical.perQuestion,evaluateQueryAtK);
    const gate=fixedGate(score,allScores.control,historical);
    const report={name,model,planSha256:sha(planFile),rankingsSha256:sha(ranksFile),
      officialScore:score,againstFreshControl:fresh,againstHistoricalBest:archived,
      gate:{...gate,passed:name!=="control"&&gate.passed},
      perModelEndToEndLatencyMeasured:false,latencyNote:"Official zero latency defaults are unmeasured.",
      sourceMessages:4822,inputQuestions:105,scoreableQuestions:76,emptyGoldQuestions:29};
    fs.writeFileSync(path.join(out,name+".json.gz"),gzipSync(Buffer.from(JSON.stringify(report)+"\n"),{level:9}),{flag:"wx"});
    reports.push({name,at5:score.at5,at10:score.at10,perCategory:score.perCategory,
      modelBytes:model.files["rerank.onnx"].bytes,gate:report.gate,
      againstFreshControl:{paired:fresh.paired,firstFiveChanged:fresh.firstFiveChanged,orderedRankingChanged:fresh.orderedRankingChanged},
      againstHistoricalBest:{paired:archived.paired,firstFiveChanged:archived.firstFiveChanged,orderedRankingChanged:archived.orderedRankingChanged},
      scoredSha256:sha(path.join(out,name+".json.gz"))});
  }
  const eligible=reports.filter(r=>r.gate.passed).sort(selectedOrder);
  const summary={status:eligible.length?"DEVELOPMENT_ONLY_PASS":"ALL_CANDIDATES_REJECTED",selected:eligible[0]?.name??null,
    planSha256:sha(planFile),rankingsSha256:sha(ranksFile),scorerSha256:sha(metricFile),
    historicalScoreSha256:sha(historicalFile),inputQuestions:105,scoreableQuestions:76,sourceMessages:4822,
    historicalBestAt5:historical.at5,historicalBestAt10:historical.at10,allCandidates:reports,
    passingCandidates:eligible.map(r=>r.name),fullEvaluation:false,independentValidation:false,
    perModelEndToEndLatencyMeasured:false,
    caveat:"Exposed public development data; model-export pairing shares candidate geometry and is not a speed comparison. Round6 gate/results remain unchanged."};
  write(path.join(out,"summary.json"),summary);
  console.log(JSON.stringify(summary,null,2));
}

if(process.argv[1]&&pathToFileURL(path.resolve(process.argv[1])).href===import.meta.url)
  await main(process.argv.slice(2));

"""Run frozen full historical candidate with fresh source-only feature inference."""
import argparse, hashlib, importlib.util, json, os, runpy, subprocess, sys, time, uuid
from pathlib import Path
from datetime import datetime, timezone
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
def need(ok,msg):
    if not ok: raise ValueError(msg)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p): return json.loads(p.read_bytes())
def write(p,v):
    with p.open("x") as f: json.dump(v,f,indent=2,allow_nan=False); f.write("\n")
def utc(): return datetime.now(timezone.utc).isoformat()
def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--parent",type=Path,required=True)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--models",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--trial",type=int,choices=(1,2,3),required=True)
    p.add_argument("--commit",required=True)
    a=p.parse_args()
    freeze_path=HERE/"full-freeze.json"
    freeze=load(freeze_path)
    need(subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip()==a.commit,"Wrapper HEAD mismatch")
    for name in ("full-freeze.json","full_worker.py","full_score.mjs","screen.py","plan.json"):
        path=HERE/name
        need(path.read_bytes()==subprocess.check_output(["git","-C",str(ROOT),"show",a.commit+":"+str(path.relative_to(ROOT))]),"Published wrapper mismatch "+name)
    need(sha(HERE/"plan.json")==freeze["planSha256"],"Development plan changed")
    need((HERE/"screen.py").read_bytes()==subprocess.check_output(["git","-C",str(ROOT),"show",freeze["developmentSourceCommit"]+":"+str((HERE/"screen.py").relative_to(ROOT))]),"Selected scientific selector changed")
    need(sha(HERE/"development-receipts/summary.json")==freeze["developmentSummarySha256"],"Development summary changed")
    dev=load(HERE/"development-receipts/summary.json")
    need(dev["status"]=="DEVELOPMENT_ONLY_PASS" and dev["selected"]==freeze["selected"],"No selected candidate")
    parent=a.parent.resolve()
    old=parent/"benchmarks/reports/round5-20261211/convomem-quality"
    loader=ROOT/"benchmarks/reports/round5-20261211/convomem-quality/portable/replay.py"
    need(sha(loader)==freeze["portableLoaderSha256"],"Portable loader changed")
    portable=module(loader,"portable_loader")
    parent_freeze=portable.read_parent(parent)
    verified=portable.verify_parent_source(parent,parent_freeze)
    need(sha(a.source)==freeze["sourceOnlySha256"],"Source input changed")
    queries=load(a.source)
    need(len(queries)==525,"Complete population required")
    portable.protect_output(a.out,(ROOT,parent,a.models,a.source))
    runtime,files,locations=portable.capture_runtime(parent_freeze)
    reranker,embedding,selection,settings,load_ms=portable.load_scientific_models(parent,parent_freeze,a.models)
    collect=module(old/"collect_features.py","pinned_collect")
    prior_path=list(sys.path)
    screen=runpy.run_path(str(HERE/"screen.py"),run_name="round6_selector")
    sys.path[:]=prior_path
    screen["contracts"]()
    from benchmarks.dialogue_multihop import select_hybrid
    import benchmarks.dialogue_multihop as dh
    need(Path(dh.__file__).resolve()==parent/"benchmarks/dialogue_multihop.py","Unpinned feature implementation")
    need(sum(collect.source_count(q) for q in queries)==24696,"Message population changed")
    if a.trial>1:
        first=a.out.parent/"trial-1"
        gate=load(first/"audit.json")
        need(gate["gatePassed"] and gate["freezeSha256"]==sha(freeze_path) and gate["sourceCommit"]==a.commit and gate["rawSha256"]==sha(first/"retrieval.jsonl"),"Trial 1 continuation gate not passed")
        need(load(first/"runtime.json")["runtime"]==runtime,"Repeat runtime differs")
    a.out.mkdir(parents=True)
    write(a.out/"runtime.json",{"runtime":runtime,"locations":locations,"files":files,"differencesFromParent":portable.differences_from_parent(runtime,parent_freeze),"settings":settings})
    identity={"trial":a.trial,"executionId":str(uuid.uuid4()),"startedAt":utc(),"sourceCommit":a.commit,"freezeSha256":sha(freeze_path),"sourceOnlySha256":sha(a.source),"parentPinnedFilesVerified":verified,"parentSourceCommit":freeze["parentSourceCommit"],"runtimeSha256":sha(a.out/"runtime.json"),"modelLoadMs":load_ms,"freshInference":True}
    write(a.out/"started.json",identity)
    raw=a.out/"retrieval.jsonl"; start=time.perf_counter()
    with raw.open("x") as f:
        for i,q in enumerate(queries):
            row=collect.collect(q,reranker,embedding,selection)
            features=row.pop("features"); ordinals=row.pop("originalOrdinals"); cap=row["effectiveCap"]
            positions=[tuple(x) for x in features["positions"]]
            tick=time.perf_counter()
            control=select_hybrid(q["question"],**features,selection=selection,limit=cap)
            control_ms=(time.perf_counter()-tick)*1000
            tick=time.perf_counter()
            candidate=screen["novelty_tail"](positions,features["own"],features["context"],control[:5],cap,freeze["selected"])
            selector_ms=(time.perf_counter()-tick)*1000
            need(candidate[:5]==control[:5] and len(candidate)==len(control)<=cap and len(set(candidate))==len(candidate) and set(candidate)<=set(positions),"Output/prefix/budget mismatch")
            convert=lambda found:[[ordinals[s],t] for s,t in found]
            receipt={"index":i,**row,"candidateCount":len(positions),"controlCoordinates":convert(control),"coordinates":convert(candidate),"controlSelectorMs":control_ms,"candidateTailSelectorMs":selector_ms}
            f.write(json.dumps(receipt,separators=(",",":"),allow_nan=False)+"\n"); f.flush()
            if (i+1)%25==0: print(json.dumps({"trial":a.trial,"completed":i+1,"elapsedSeconds":time.perf_counter()-start}),flush=True)
    write(a.out/"completion.json",{**identity,"completedAt":utc(),"inputQuestions":525,"durationMs":(time.perf_counter()-start)*1000,"rawSha256":sha(raw)})
if __name__=="__main__": main()

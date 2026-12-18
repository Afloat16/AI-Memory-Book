"""Run the same per-persona jobs as harness.run.prepare as sources arrive."""
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
import multiprocessing as mp
import os
from pathlib import Path
from time import monotonic, sleep
from harness.run import ROOT, N, source, stream, prepare_persona, digest, check, compact

def ready(group):
    name=Path(group[0][1]["chat_history_32k_link"]).name
    return (ROOT / "history" / (name + ".gz")).is_file()

def run(out):
    out.mkdir(parents=True, mode=0o700, exist_ok=True)
    check(not any(out.iterdir()), "use a fresh queue directory")
    rows, signature=source(ROOT)
    people=stream.group_rows_by_persona(rows)
    print("questions", len(rows), "people", len(people), "csv", signature,flush=True)
    waiting=dict(people)
    running=set()
    history_hashes,hashes={},{}
    start=monotonic()
    with ProcessPoolExecutor(max_workers=3,mp_context=mp.get_context("spawn")) as workers:
        while waiting or running:
            for pid,group in list(waiting.items()):
                if len(running)>=5:break
                if ready(group):
                    running.add(workers.submit(prepare_persona,(ROOT,out,pid,group)))
                    del waiting[pid]
            if not running:
                check(monotonic()-start<2400,"missing source files")
                sleep(2)
                continue
            done,running=wait(running,timeout=2,return_when=FIRST_COMPLETED)
            for future in done:
                pid,source_hash,results=future.result()
                history_hashes[str(pid)]=source_hash
                hashes.update(results)
                if len(history_hashes)%10==0:
                    print("prepared", len(history_hashes),len(hashes),round(monotonic()-start),flush=True)
    check(len(history_hashes)==len(people)==200 and set(hashes)==set(range(N)), "incomplete queue")
    ordered=[hashes[i] for i in range(N)]
    manifest=dict(dataset_sha256=signature,histories=dict(sorted(history_hashes.items())),prompts=ordered,ordered_sha256=digest("".join(ordered)))
    (out/"manifest.json").write_text(compact(manifest)+"\n")
    print("frozen prompts",len(ordered),manifest["ordered_sha256"],flush=True)
if __name__=='__main__':run(Path(os.environ["OMNI_PM_DIR"]).resolve())

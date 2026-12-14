"""Independently audit the immutable hosted artifact's receipts without rerunning inference.

This audit verifies exact archived bytes, frozen row/guard parity, arithmetic,
rendering, and occurrence predicates. The original persisted SQLite files and
full original document corpus are not included in the artifact; their direct
checks are evidenced by the preserved hosted audits, not re-executed here.
"""
from pathlib import Path
from collections import Counter
import argparse, gzip, hashlib, json, math, re, statistics, zipfile

EXPECTED_ZIP_SHA = "3d001e097f8f45eb21f105d2a95c3edd9b837b4584d34e92888b2ace9b4d47c2"
EXPECTED_PLAN_SHA = "2caa319a2455f8e10159c60d17ce3747be79b2f7e8a3d5a32128c8ac5f535a91"
EXPECTED_SOURCE = "fee80a8d0cc390a18d81fb9b25e6bb345bb0da32"
checks = Counter()

def require(value, label):
    if not value:
        raise ValueError(label)
    checks[label.split(":")[0]] += 1

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)

def rows(path):
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return [json.loads(line) for line in raw.splitlines() if line]

def close(a, b, label):
    require(isinstance(a, (int,float)) and isinstance(b, (int,float)) and
            math.isfinite(a) and math.isfinite(b) and abs(a-b) < 1e-12, label)

def compare_nested(actual, expected, label):
    if isinstance(expected, dict):
        require(actual.keys() == expected.keys(), label + ":keys")
        for key in expected:
            compare_nested(actual[key], expected[key], label + "/" + key)
    elif isinstance(expected, (float, int)) and not isinstance(expected, bool):
        close(actual, expected, label)
    else:
        require(actual == expected, label)

def summary(current, before):
    require([x["id"] for x in current] == [x["id"] for x in before], "paired_order")
    group = {}
    for name in sorted({x["group"] for x in current}):
        new = [r["score"] for r in current if r["group"] == name]
        old = [r["score"] for r in before if r["group"] == name]
        group[name] = dict(questions=len(new), score=statistics.mean(new),
                           baseline_score=statistics.mean(old),
                           delta=statistics.mean(new)-statistics.mean(old))
    delta = [n["score"]-o["score"] for n,o in zip(current,before,strict=True)]
    return dict(questions=len(current),score=statistics.mean(r["score"] for r in current),
                baseline_score=statistics.mean(r["score"] for r in before),
                mean_delta=statistics.mean(delta),groups=group,
                positive_overlap=sum(r["score"]>0 for r in current),
                complete_coverage=sum(r["score"]==1 for r in current),
                paired_vs_v2=dict(wins=sum(d>1e-12 for d in delta),
                                  losses=sum(d < -1e-12 for d in delta),
                                  ties=sum(abs(d)<=1e-12 for d in delta)))

def main(base):
    p = base/"extracted"
    require(sha((base/"round7-legal-official-49075657672.zip").read_bytes()) == EXPECTED_ZIP_SHA,
            "github_zip_digest")
    with zipfile.ZipFile(base/"round7-legal-official-49075657672.zip") as z:
        require(len(z.namelist()) == len(set(z.namelist())) == 29, "zip_member_count")
        for name in z.namelist():
            target = (p/name).resolve()
            if p.resolve() not in target.parents:
                raise ValueError("Archive member escapes the extraction directory")
        if not p.exists():
            p.mkdir()
            z.extractall(p)
        for name in z.namelist():
            require(z.read(name) == (p/name).read_bytes(), "zip_extracted_bytes")
    inventory = read(p/"artifact-inventory.json")
    require(inventory["source_commit"] == EXPECTED_SOURCE and inventory["workflow_run"] == "49075657672",
            "inventory_identity")
    for name, info in inventory["files"].items():
        raw=(p/name).read_bytes()
        require(len(raw)==info["bytes"] and sha(raw)==info["sha256"], "inventory_file_identity")
    checksum_rows=(p/"SHA256SUMS").read_text().splitlines()
    for line in checksum_rows:
        expected, name=line.split(maxsplit=1)
        require(sha((p/name.lstrip("*")).read_bytes())==expected, "sha256sums")
    for name, info in read(p/"lossless-archive.json")["files"].items():
        raw=(p/name).read_bytes(); original=gzip.decompress(raw)
        require(len(raw)==info["compressed_bytes"] and sha(raw)==info["compressed_sha256"],
                "lossless_compressed")
        require(len(original)==info["source_bytes"] and sha(original)==info["source_sha256"],
                "lossless_original")
    plan=read(p/"plan.json")
    require(sha((p/"plan.json").read_bytes())==EXPECTED_PLAN_SHA,"frozen_plan")
    require((p/"runtime-before.json").read_bytes()==(p/"runtime-after.json").read_bytes(),"runtime_parity")
    done=read(p/"execution-completed.json")
    require(done["status"]=="PASS_FRESH_OFFICIAL_CLI_STORE_RESPONSE_PARITY" and
            done["source_commit"]==EXPECTED_SOURCE and done["plan_sha256"]==EXPECTED_PLAN_SHA,
            "host_completion")
    require(done["processes"]==read(p/"process-exits.json") and
            len(done["processes"])==5 and all(x["exit_code"]==0 for x in done["processes"]),
            "process_exit_receipts")
    require(done["paid_model_calls"]==0 and done["official_cli_invocations"]==1,
            "execution_scope")
    for field in ("reference_rows","baseline_rows","guard_reference_rows","split_path","document_receipts"):
        f=base/"reference"/plan[field]
        require(sha(f.read_bytes())==plan["evidence_hashes"][plan[field]],"frozen_reference_identity")
    expected=rows(base/"reference"/plan["reference_rows"])
    baseline=rows(base/"reference"/plan["baseline_rows"])
    guard_ref=rows(base/"reference"/plan["guard_reference_rows"])
    official=read(p/"official-result.json.gz")
    receipt=rows(p/"retrieval-receipts.jsonl.gz")
    verified=rows(p/"response-audit/verified-queries.jsonl.gz")
    audit=read(p/"response-audit/source-audit.json")
    require(verified==expected,"all776_exact_frozen_rows")
    require(len(expected)==len(baseline)==len(guard_ref)==len(official["results"])==len(receipt)==776,
            "complete_population")
    require(len({x["id"] for x in expected})==776,"unique_queries")
    require(official["dataset"]=="legalbench-rag" and official["split"]=="mini" and
            official["mode"]=="retrieval" and official["category"] is None and
            official["memory_provider"]=="ai-memory-book-sections-guarded" and
            official["score_type"]=="recall@5" and official["oracle"] is False and
            official["answer_llm"] is None and official["judge_llm"] is None and
            official["ingested_docs"]==714 and official["total_queries"]==776,
            "official_protocol")
    occurrences=Counter(); decisions=Counter(); omitted_by_unguarded=0
    for prior, scored, call, guard in zip(expected,official["results"],receipt,guard_ref,strict=True):
        require(scored["query_id"]==prior["id"] and call["query"]==scored["query"],"query_identity")
        require(scored["score"]==prior["score"] and scored["correct"] is prior["correct"] and
                scored["judge_reason"]==prior["reason"] and scored["meta"]["group"]==prior["group"],
                "actual_official_row_parity")
        require(call["k"]==5 and call["filters"]=={"max_tokens":4096},"query_limits")
        raw=call["provider_raw"]; docs=call["documents"]
        spans=[x["spans"][0] for x in raw["selected_source_spans"]]
        require(spans==prior["spans"] and len(spans)==len(docs)<=5,"actual_span_parity")
        seen=[]
        for span, declaration, doc in zip(spans,raw["selected_source_spans"],docs,strict=True):
            a,b=span
            require(type(a) is int and type(b) is int and 0<=a<b and len(doc["content"])==b-a,
                    "slice_coordinate_integrity")
            require(not any(a<y and x<b for x,y in seen),"nonoverlapping_source_slices")
            seen.append((a,b))
            require(declaration["document_id"]==doc["id"]==f'lb-{prior["route"]:04d}' and
                    doc["source_ids"]==[doc["id"]] and doc["user_id"]==call["user_id"],
                    "source_identity")
        rendered="\n\n".join([f"## Retrieved memories ({len(docs)})"]+
                                [f'{i}. [{d["id"]}] ← {d["id"]}\n{d["content"]}' for i,d in enumerate(docs,1)])
        require(scored["context"]==rendered,"actual_context_rendering")
        require(scored["answer"]==f"{len(docs)} memories retrieved" and scored["reasoning"]=="",
                "retrieval_response_rendering")
        require(0<=prior["tokens"]<=4096,"recorded_joined_budget")
        require({"id":prior["id"],"route":prior["route"],**raw["guard"]}==guard,"all776_exact_guard_parity")
        g=raw["guard"]; adopted=g["adopted_adaptive"]
        require(spans==(g["adaptive_spans"] if adopted else g["baseline_spans"]),"guard_actual_selection")
        require(g["baseline_query_anchor_count"]==len(g["query_anchor_occurrences"]),"guard_anchor_count")
        omissions=0
        for anchor in g["query_anchor_occurrences"]:
            a,b=anchor["start"],anchor["end"]
            covered=any(x<=a and b<=y for x,y in g["adaptive_spans"])
            protected=any(x<=a and b<=y for x,y in g["baseline_spans"])
            retained=any(x<=a and b<=y for x,y in spans)
            require(anchor["retained"] is covered and protected and retained,"protected_occurrence")
            omissions+=not covered; occurrences[anchor["kind"]]+=1
        require(omissions==g["omitted_anchor_count"],"prospective_omission_count")
        require(adopted is (bool(g["query_anchor_occurrences"]) and omissions==0),"source_only_guard_predicate")
        require(g["output_changed_from_v2"] is (spans!=g["baseline_spans"]),"changed_span_indicator")
        omitted_by_unguarded+=omissions
        decisions["adoptions" if adopted else "fallbacks"]+=1
        decisions["changed_spans"]+=g["output_changed_from_v2"]
    for key,values in (("avg_retrieve_time_ms",[r["retrieve_time_ms"] for r in official["results"]]),
                       ("avg_context_tokens",[r["context_tokens"] for r in official["results"]])):
        require(all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and v>=0 for v in values),
                "finite_costs")
        require(official[key]==round(sum(values)/len(values),1),"current_cost_aggregate")
    close(official["accuracy"],statistics.mean(r["score"] for r in expected),"official_mean")
    require(official["correct"]==sum(r["correct"] for r in expected)==703,"positive_overlap_count")
    dev=set(read(base/"reference"/plan["split_path"])["dev_query_ids"])
    require(len(dev)==267 and dev<={x["id"] for x in expected},"development_partition")
    partitions={}
    allids={r["id"] for r in expected}
    for key,ids in (("all776",allids),("development267",dev),("historical509",allids-dev)):
        partitions[key]=summary([r for r in expected if r["id"] in ids],[r for r in baseline if r["id"] in ids])
        compare_nested(partitions[key],audit["partitions"][key],"partition/"+key)
    actual_losses=[{"id":r["id"],"group":r["group"],"delta":r["score"]-b["score"],"baseline":b,"candidate":r}
                   for r,b in zip(expected,baseline,strict=True) if r["score"]<b["score"]-1e-12]
    require(actual_losses==read(p/"response-audit/individual-losses.json"),"all15_loss_rows")
    store=read(p/"store-audit/full-store-audit.json")
    require(store["status"]=="PASS_COMPLETE_ACTUAL_NATIVE_STORE" and store["documents"]==714 and
            store["native_sessions_equal_originals"] is True and store["directory_equals_originals"] is True and
            store["full_original_content_verified"] is True,"hosted_store_evidence")
    source_raw=(p/"store-audit/full-store-content-receipts.jsonl").read_bytes()
    require(source_raw==(base/"reference"/plan["document_receipts"]).read_bytes() and
            sha(source_raw)==store["document_content_receipt_sha256"],"all714_source_receipt_parity")
    content=rows(p/"store-audit/full-store-content-receipts.jsonl"); mapping=read(p/"source-mapping.json.gz")
    require(len(content)==len(mapping)==714 and len({r["document_id"] for r in content})==714,"source_population")
    for i,(c,m) in enumerate(zip(content,mapping,strict=True),1):
        identity="amb_"+hashlib.sha256(json.dumps(str(i),ensure_ascii=False).encode()).hexdigest()
        require(m=={"project":identity,"session":f"document-{i-1:012d}","document_id":f"lb-{i:04d}","user_id":str(i)}
                and c["project"]==identity and c["session"]==m["session"] and c["document_id"]==m["document_id"],
                "source_mapping")
    require(decisions=={"adoptions":512,"fallbacks":264,"changed_spans":238},"guard_decision_summary")
    require(occurrences=={"query_term":36616} and omitted_by_unguarded==1083,"guard_occurrence_summary")
    report={"status":"PASS_ARCHIVE_AND_FROZEN_RECEIPT_VERIFICATION",
            "source_commit":EXPECTED_SOURCE,"workflow_run":49075657672,"artifact_id":16659877211,
            "zip_sha256":EXPECTED_ZIP_SHA,"artifact_bytes":4658592,
            "verified_inventory_files":len(inventory["files"]),"checks_total":sum(checks.values()),
            "checks_by_kind":dict(checks),"official_mean":official["accuracy"],"partitions":partitions,
            "current_run_cost":{k:official[k] for k in ("ingestion_time_ms","avg_retrieve_time_ms","avg_context_tokens")},
            "guard_decisions":dict(decisions),"protected_occurrences":dict(occurrences),
            "unguarded_prospective_omissions":omitted_by_unguarded,
            "hosted_native_store_audit_status":store["status"],
            "local_scope":"Archive and frozen receipt verification only: no inference, new official CLI run, source-corpus reread, persisted SQLite reread or retokenization.",
            "limits":["Original native/directory SQLite files were intentionally excluded from artifact; their all714 direct audit ran in the hosted job and its pinned receipts are preserved.",
                      "The full original text corpus and tokenizer encoding are not part of this local verification; source-slice and token recount evidence is from the preserved hosted audit.",
                      "All776 questions are exposed historical regression, not hidden holdout; organizer acceptance and leaderboard rank remain unconfirmed."]}
    (base/"independent-receipt-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({k:report[k] for k in ("status","checks_total","official_mean","current_run_cost","guard_decisions","protected_occurrences")},indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("base",type=Path)
    main(parser.parse_args().base)

"""Read-only loss diagnosis. No retrieval, official scoring, or guard evaluation."""
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re

from benchmarks import amb_sections_v2_provider as v2
from memory_bench.dataset import get_dataset

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PRIOR = HERE.parent / "legal"
NUMBER = re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?:%)?(?!\w)")


def load_rows(path):
    return [json.loads(line) for line in gzip.decompress(path.read_bytes()).splitlines()]


def contained(a, b, spans):
    return any(left <= a and b <= right for left, right in spans)


def source_anchors(text, question, spans):
    wanted = set(v2._words(question))
    numbers = set(NUMBER.findall(question))
    found = []
    for left, right in spans:
        for match in v2.baseline._WORD.finditer(text[left:right]):
            terms = set(v2._words(match.group()))
            shared = terms & wanted
            if shared:
                found.append({"start": left + match.start(), "end": left + match.end(), "kind": "query_term", "value": sorted(shared)[0]})
        for match in NUMBER.finditer(text[left:right]):
            if match.group() in numbers:
                found.append({"start": left + match.start(), "end": left + match.end(), "kind": "query_number", "value": match.group()})
    return found


def main():
    plan = json.loads((PRIOR / "plan.json").read_bytes())
    baseline = load_rows(PRIOR / "development/baseline/queries.jsonl.gz")
    policies = {name: load_rows(PRIOR / "development" / name / "queries.jsonl.gz") for name in plan["policies"]}
    ds = get_dataset("legalbench-rag")
    documents = ds.load_documents("mini")
    queries = {q.id: q for q in ds.load_queries("mini")}
    if len(documents) != 714 or len(queries) != 776:
        raise ValueError("Original data population differs")
    if not all(doc.filename == doc.id + ".txt" for doc in documents):
        raise ValueError("Neutral filename profile changed")
    records = []
    for policy, rows in policies.items():
        for base, row in zip(baseline, rows, strict=True):
            if row["id"] != base["id"] or row["route"] != base["route"]:
                raise ValueError("Prior population or routing differs")
            # Existing group and scores identify diagnostic cases only.
            if base["group"] != "maud" or row["score"] >= base["score"] - 1e-12:
                continue
            query = queries[base["id"]]
            _, question = v2._parts(query.query)
            text = documents[base["route"] - 1].content
            anchors = source_anchors(text, question, base["spans"])
            omitted = [a for a in anchors if not contained(a["start"], a["end"], row["spans"])]
            original_terms = {a["value"] for a in anchors}
            candidate_terms = {a["value"] for a in source_anchors(text, question, row["spans"])}
            examples = []
            for a in omitted[:3]:
                examples.append({**a, "source_context": text[max(0,a["start"]-100):min(len(text),a["end"]+160)]})
            records.append({"policy": policy, "id": base["id"], "question": question,
                            "old_score": base["score"], "existing_candidate_score": row["score"],
                            "baseline_spans": base["spans"], "existing_candidate_spans": row["spans"],
                            "baseline_query_anchor_count": len(anchors), "omitted_anchor_count": len(omitted),
                            "omitted_occurrences_by_term": dict(Counter(a["value"] for a in omitted)),
                            "distinct_query_terms_no_longer_present": sorted(original_terms-candidate_terms),
                            "examples": examples})
    report = {"created_at_utc":datetime.now(timezone.utc).isoformat(),
              "scope":"Post-result source-only diagnosis of the existing MAUD losses. No new retrieval/scoring/guard scores; no gold spans read by diagnostic logic.",
              "prior_plan_sha256": hashlib.sha256((PRIOR/"plan.json").read_bytes()).hexdigest(),
              "prior_summary_sha256":hashlib.sha256((PRIOR/"development/summary.json").read_bytes()).hexdigest(),
              "diagnostic_cases":len(records), "cases_with_omitted_query_occurrences":sum(r["omitted_anchor_count"]>0 for r in records),
              "cases_with_lost_distinct_query_terms":sum(bool(r["distinct_query_terms_no_longer_present"]) for r in records),
              "records":records}
    with (HERE/"source-loss-diagnosis.json").open("x") as f:
        json.dump(report,f,indent=2,ensure_ascii=False);f.write("\n")
    print(json.dumps({k:v for k,v in report.items() if k!="records"},indent=2))
    for r in records:
        print(json.dumps({k:v for k,v in r.items() if k not in ("examples","baseline_spans","existing_candidate_spans")},ensure_ascii=False))


if __name__ == "__main__":main()

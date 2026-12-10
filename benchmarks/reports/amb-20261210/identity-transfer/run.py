"""Check exact scoped ID sets with the registered provider and AMB's query filter."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from memory_bench.dataset.precisionmembench import PrecisionMemBenchDataset
from memory_bench.memory import get_memory_provider
from memory_bench.models import Document, Query

HERE = Path(__file__).resolve().parent
PROVIDER = "ai-memory-book-identity"
LIMIT = 20


def main():
    raw = (HERE / "transfer.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != (HERE / "transfer.sha256").read_text().split()[0]:
        raise ValueError("Transfer fixture does not match its frozen digest")
    fixture = json.loads(raw)
    documents = [Document(id=n["id"], content=n["text"], user_id=n["user_id"],
                          tags=n["tags"]) for n in fixture["notes"]]
    lookup = {doc.id: doc for doc in documents}
    if len(lookup) != len(documents):
        raise ValueError("Note IDs must be globally unique for leakage checks")
    dataset = PrecisionMemBenchDataset()
    provider = get_memory_provider(PROVIDER)
    provider.initialize()
    cases = []
    with TemporaryDirectory(dir=HERE) as folder:
        provider.prepare(Path(folder))
        provider.ingest(documents)
        for row in fixture["queries"]:
            query = Query(id=row["id"], query=row["text"], user_id=row["user_id"],
                          meta={"scope": row["scope"]}, gold_ids=[], gold_answers=[])
            hits, _ = provider.retrieve(query.query, k=LIMIT, user_id=query.user_id,
                                        filters=dataset.retrieval_filter(query))
            actual = {doc.id for doc in hits}
            expected = set(row["expected"])
            scopes = {"scope:" + scope for scope in row["scope"]}
            cross_user = sorted(i for i in actual if lookup[i].user_id != query.user_id)
            cross_scope = sorted(i for i in actual if not scopes.intersection(lookup[i].tags))
            case = dict(id=query.id, expected=sorted(expected), actual=sorted(actual),
                        exact=actual == expected, cross_user=cross_user, cross_scope=cross_scope)
            cases.append(case)
            if not case["exact"]:
                print(row["id"], query.query, "expected", case["expected"], "got", case["actual"])
    report = dict(provider=PROVIDER, k=LIMIT, fixture_sha256=digest, notes=len(lookup),
                  queries=len(cases), exact=sum(c["exact"] for c in cases),
                  cross_user=sum(bool(c["cross_user"]) for c in cases),
                  cross_scope=sum(bool(c["cross_scope"]) for c in cases))
    print(json.dumps(report, indent=2))
    (HERE / "results.json").write_text(json.dumps({**report, "cases": cases}, indent=2) + "\n")


if __name__ == "__main__":
    main()

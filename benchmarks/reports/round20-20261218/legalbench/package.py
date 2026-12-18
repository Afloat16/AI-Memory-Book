"""Verify two complete outputs and prepare the ordinary additive AMB artifacts."""
from pathlib import Path
from hashlib import sha256
import gzip
import json
import sys


def digest(b):
    return sha256(b).hexdigest()


def load(blob):
    return json.loads(gzip.decompress(blob))


def package(first, second, previous, reference, manifest, output):
    name = 'ai-memory-book-heading'
    relative = Path('legalbench-rag') / name / 'retrieval/mini.json'
    received = [(d / relative).read_bytes() for d in [first, second]]
    old_data, ref_data = previous.read_bytes(), reference.read_bytes()
    before, control = load(old_data), load(ref_data)
    raw, data = list(map(json.loads, received))
    assert all(r['oracle'] is False and r['total_queries'] == 776 and r['ingested_docs'] == 714
               for r in [before, control, raw, data])
    assert control['run_name'] == 'hindsight-no-filenames'
    assert before['run_name'] == 'ai-memory-book-sections-batched'
    assert data['memory_provider'] == raw['memory_provider'] == name
    for x, y in zip(raw['results'], data['results'], strict=True):
        for a in [x, y]:
            assert a['raw_response'] is None
            del a['raw_response']
        assert {k:v for k,v in x.items() if k != 'retrieve_time_ms'} == {
            k:v for k,v in y.items() if k != 'retrieve_time_ms'}
    def compare(system):
        rows = {r['query_id']: r for r in system['results']}
        assert len(rows) == 776
        changes = []
        for x in data['results']:
            y = rows[x['query_id']]
            assert x['query'] == y['query']
            for r in (x, y):
                assert r['meta']['retrieval_limit'] == 5
                assert r['meta']['retrieval_filter'] == {'max_tokens':4096}
            changes.append(x['score'] - y['score'])
        return dict(score=system['accuracy'], precision=system['metrics']['precision@5'],
                    improved=sum(v>0 for v in changes), unchanged=changes.count(0),
                    regressed=sum(v<0 for v in changes), change_points=sum(changes)*100/len(changes))
    comparisons = {r['run_name']: compare(r) for r in [before, control]}
    idx = json.loads(manifest.read_bytes())
    path = str(Path('outputs') / relative)
    assert all(x['path'] != path for x in idx)
    entry = {k:data.get(k) for k in idx[-1]}
    entry.update(path=path, memory=name)
    assert set(entry)==set(idx[-1])
    updates = idx + [entry]
    packed = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode()
    blob = gzip.compress(packed, mtime=0)
    assert load(blob) == data
    dest = output / (path+'.gz')
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(blob)
    (output / "results-manifest.json").write_text(json.dumps(updates, indent=2, ensure_ascii=False))
    return dict(dataset_archive_sha256="27431be37db9b1db23f8ab790a42d076adb1f72d7f9e7562e36a10573405f88d",
                amb_adapter_parent="513f5b98e8aaf215bb9f524bb23b8a31da59ee0e",
                product="aeb81a1e6021219d57b400f06710dee8f674cbd5",
                upstream="0bdeccdce268c9ca70330497d459f18a0e8c1f08",
                prior_gzip_sha256=digest(old_data), neutral_reference_gzip_sha256=digest(ref_data),
                first_sha256=digest(received[0]), second_sha256=digest(received[1]),
                rows_equal_excluding_timing=776, dropped_null_raw_responses=776,
                manifest_existing=len(idx), appended=entry, metrics=data['metrics'],
                publication_gzip_sha256=digest(blob), publication_json_sha256=digest(packed),
                publication_gzip_bytes=len(blob), comparisons=comparisons)


if __name__ == '__main__':
    print(json.dumps(package(*map(Path, sys.argv[1:])), indent=2))

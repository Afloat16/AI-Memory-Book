"""Conservative provider count across AMB, keeping imported rows separate."""
from collections import Counter
import json
from pathlib import Path
import sys


def count(root):
    local = json.loads((root / 'results-manifest.json').read_text())
    external = json.loads((root / 'external_results.json').read_text())
    local = [r for r in local if r.get('total_queries', 0) and r.get('accuracy') is not None]
    imported = [(k, r) for k, dataset in external.items() for rows in dataset.values()
                for r in rows if r.get('accuracy') is not None]
    # Count only a conservative subset of named memory products.
    allowed = """hindsight cognee mem0 honcho zep langmem letta memmachine memobase supermemory
                 memos a-mem gbrain agentmemory atomicmemory yourmemory memorybank evermemos mempalace
                 graphon memexa funes""".split()
    def canonical(s):
        name = s.lower().split()[0]
        if name.startswith('hindsight-'):
            name = 'hindsight'
        return name if name in allowed else None
    direct = set(filter(None, (canonical(x['memory']) for x in local)))
    quoted = set(filter(None, (canonical(x['memory']) for _, x in imported)))
    legal = [r for r in local if r['dataset'] == 'legalbench-rag']
    comparison = [r for k, r in imported if k == 'legalbench-rag']
    return dict(direct_rows=len(local), direct_labels=dict(sorted(Counter(x['memory'] for x in local).items())),
                eligible_direct_lower_bound=sorted(direct),
                imported_rows=len(imported), imported_labels=len(set(r['memory'] for _,r in imported)),
                additional_imported_projects=sorted(quoted-direct), total_lower_bound=len(direct | quoted),
                legal_direct={r['run_name']:r['accuracy'] for r in legal},
                legal_imported={r['memory']:r['accuracy'] for r in comparison})


if __name__ == '__main__':
    print(json.dumps(count(Path(sys.argv[1])), indent=2))

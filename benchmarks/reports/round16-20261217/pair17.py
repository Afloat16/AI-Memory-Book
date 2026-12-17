"""Paired public development comparison of entire runs. Never select individual answers."""
from verify17 import score
from pathlib import Path
import json, statistics, random, sys, collections


def compare(data, a, b):
    results=[score(path,data) for path in (a,b)]
    reference={q['question_uuid']:(r['domain'].upper(),q['type']) for r in data for q in r['qa_pairs']}
    denom=collections.Counter(reference.values())
    if len(denom)!=24:
        raise ValueError('missing domain/capability pairs')
    def outcomes(p):
        return {r['episode_id']:dict(zip(r['question_uuid_list'],r['llm_as_judge_score_list'],strict=True)) for r in map(json.loads,open(p))}
    first,second=outcomes(a),outcomes(b)
    wins=losses=0
    delta=collections.defaultdict(list)
    for eid,obs in first.items():
        contribution=0
        for uid,value in obs.items():
            change=int(second[eid][uid])-int(value)
            wins+=change==1
            losses+=change==-1
            domain,cap=reference[uid]
            contribution+=change/denom[domain,cap]/24
        delta[domain].append(contribution)
    rng=random.Random(20261217)
    # Within-domain resampling by episode. Hold the original cell weights fixed.
    samples=sorted(sum(sum(rng.choices(ds,k=len(ds))) for ds in delta.values()) for _ in range(5000))
    diff=results[1]['overall_avg']-results[0]['overall_avg']
    return dict(self_assessment_only=True,selected='timeline' if diff>0 else 'initial',
                equal_cell_delta=diff,improved=wins,regressed=losses,unchanged=2496-wins-losses,
                unrounded_fixed_weight_interval=[samples[125],samples[4874]],
                results=results)


if __name__=='__main__':
    data=[json.loads(x) for x in Path(sys.argv[1]).read_bytes().splitlines() if x.strip()]
    print(json.dumps(compare(data,*sys.argv[2:]),indent=2))

"""Check answer coverage against the pinned inputs and the official validators."""
import collections
import hashlib
import json
import statistics
import sys
from pathlib import Path


def check(condition, msg):
    if not condition:
        raise ValueError(msg)

def score(path, inputs):
    import types
    validator=Path(__file__).with_name('submission.py').read_bytes()
    check(hashlib.sha256(validator).hexdigest()=='07de855e8d743a7726607d36d04ff48baf3e08175096e1fd3588c00e51548c41','changed upstream verifier')
    submission=types.ModuleType('submission')
    submission.__file__=str(Path(__file__).with_name('submission.py'))
    exec(compile(validator,submission.__file__,'exec'),submission.__dict__)
    valid, reason, answers=submission.validate_submission_file(path)
    check(valid,'invalid submission '+reason)
    byid={str(r['episode_id']):r for r in inputs}
    domains={k:r['domain'].upper() for k,r in byid.items()}
    caps={q['question_uuid']:q['type'] for r in inputs for q in r['qa_pairs']}
    check(len(byid)==208 and len(caps)==2496,'source cardinality')
    check(set(s['episode_id'] for s in answers)==set(byid),'wrong episode coverage')
    digests=[]
    passed=0
    for s in answers:
        rec=byid[s['episode_id']]
        check(set(s)=={'episode_id','question_uuid_list','answer_list','llm_as_judge_score_list'},'unexpected submission fields')
        check(s['question_uuid_list']==[q['question_uuid'] for q in rec['qa_pairs']],'question mismatch')
        check(all(type(t) is str and t.strip() for t in s['answer_list']),'empty prediction')
        check(all(type(t) is bool for t in s['llm_as_judge_score_list']),'invalid boolean')
        passed+=sum(s['llm_as_judge_score_list'])
        digests.extend(s['answer_list'])
    check(len(set(digests))>1500,'low answer diversity')
    result=submission.compute_scores_from_submissions(answers,dict(episode_domain=domains,question_cap=caps))
    check(result['scored_questions']==2496 and not result['coverage_warning'],'unmatched questions')
    scores=result['Score']
    check(len(scores)==6,'unexpected domain count')
    avgs={k:statistics.mean(next(iter(t.values())) for t in v) for k,v in scores.items()}
    result.update(self_assessment_only=True,episodes=len(answers),passed=passed,
                  overall_avg=statistics.mean(avgs.values()),domain_means=avgs,per_question=passed/2496,
                  unique_answers=len(set(digests)),submission_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())
    return result
if __name__=='__main__':
    print(json.dumps(score(sys.argv[1],[json.loads(x) for x in Path(sys.argv[2]).read_bytes().splitlines() if x.strip()]),ensure_ascii=False,indent=2))

"""Measure public source retention only after all output histories have been sealed."""
from collections import Counter, defaultdict
from continuation import Continuation
from hashlib import sha256
from histories import load, retrieve, stamp
from pathlib import Path
import gzip,json,re,statistics

DIGEST="9abc76b891e7666d0978115cf732d6dd6e49516152170d060b0bf73d016c8847"


def anchors(text):
    return set(re.findall(r"\b(?:[a-z]{4,}|\d{2,})\b",text.casefold()))


def subsequence(left,right):
    it=iter(right)
    return all(any(x==y for y in it) for x in left)


def pairs(lines):
    answer={}
    for raw in lines:
        day,*rows=json.loads(raw)
        if day in answer:
            raise ValueError("duplicate date")
        answer[day]=list(map(tuple,rows))
    return answer


def one(summary,name,category,before,after):
    if before and not after:
        raise ValueError("lost matched evidence")
    for cat in (category,"all"):
        r=summary[name][cat]
        r["total"]+=1
        r["before"]+=int(before)
        r["after"]+=int(after)
        r["gains"]+=int(after and not before)
        r["lost"]+=int(before and not after)


def run(archive="private.gz", digest=DIGEST, target="metrics.json"):
    with gzip.open(archive,"rb") as f:
        if sha256(f.read()).hexdigest()!=digest:
            raise ValueError("unexpected output")
    gaps=Counter()
    eligible=defaultdict(Counter)
    scores=defaultdict(lambda:defaultdict(Counter))
    sizes=[]
    index=0
    with gzip.open(archive,"rt") as saved:
        for sessions in load():
            dates=list(map(stamp,sessions))
            sources=[s["dialogue"] for s in sessions]
            memory=Continuation(dates,sources)
            flags=defaultdict(list)
            postings=defaultdict(set)
            old=defaultdict(list)
            for sid,s in enumerate(sessions):
                for k,p in enumerate(s["memory_points"]):
                    flags[p["memory_type"],p["memory_content"]].append((sid,p))
                    old[p["memory_content"]].append(sid)
                for j,m in enumerate(s["dialogue"]):
                    if m["role"]=="user":
                        for word in anchors(m["content"]):
                            postings[word].add((sid,j))
            for session in sessions:
                for q in session.get("questions",[]):
                    baseline=retrieve(index).split("\n")
                    extended=json.loads(next(saved))
                    a,b=pairs(baseline),pairs(extended)
                    ix,ambiguity=memory.decode(baseline)
                    jx,other=memory.decode(extended)
                    if not all(d in b and subsequence(row,b[d]) for d,row in a.items()):
                        raise ValueError("source loss")
                    gaps["rows"]+=1
                    gaps["retained_original_turns"]+=sum(map(len,a.values()))
                    gaps["added_turns"]+=sum(map(len,b.values()))-sum(map(len,a.values()))
                    gaps["queries_with_forward_branch"]+=int(ambiguity>0)
                    gaps["original_forward_branches"]+=ambiguity
                    gaps["extended_forward_branches"]+=other
                    gaps["unchanged"]+=int(baseline==extended)
                    sizes.append(len("\n".join(extended).encode())-len("\n".join(baseline).encode()))
                    if not 0<=sizes[-1]<=10000:
                        raise ValueError("byte budget")
                    index+=1
                    cat=q['question_type']
                    ev=q["evidence"]
                    f=eligible[cat]
                    f['records']+=1
                    if not ev:
                        f["missing_evidence"]+=1
                        continue
                    points=[flags[e["memory_type"],e["memory_content"]] for e in ev]
                    if not all(points):
                        f["missing_mapping"]+=1
                        continue
                    if any(len({sid for sid,p in group})!=1 for group in points):
                        f["multi_session_mapping"]+=1
                        continue
                    f["session_eligible"]+=1
                    targets={group[0][0] for group in points}
                    def found(keys):
                        return {i for i,j in keys if sources[i][j]["role"]=="user"}
                    covered1,covered2=found(ix),found(jx)
                    one(scores,'all_source_sessions',cat,targets<=covered1,targets<=covered2)
                    for sid in targets:
                        one(scores,'source_session_pairs',cat,sid in covered1,sid in covered2)
                    # Conservative turn proxy. At least one non-query word or
                    # multi-digit token must identify one unique historical user
                    # turn within this user's entire history. All such matches
                    # inside the annotated session must agree on its position.
                    anchors_by_source=[]
                    for group,e in zip(points,ev):
                        sid=group[0][0]
                        support=set()
                        for word in anchors(e['memory_content'])-anchors(q['question']):
                            cand=postings.get(word,set())
                            if len(cand)==1 and next(iter(cand))[0]==sid:
                                support.update(cand)
                        anchors_by_source.append(support)
                    if all(len(group)==1 for group in anchors_by_source):
                        turns=set().union(*anchors_by_source)
                        one(scores,'unique_word_turn_proxy',cat,turns<=ix,turns<=jx)
                    elif any(not group for group in anchors_by_source):
                        f["missing_turn_proxy"]+=1
                    else:
                        f["ambiguous_turn_proxy"]+=1
                    if any(len(group)!=1 for group in points):
                        f["point_collision_in_one_session"]+=1
                        continue
                    updates=[group[0] for group in points if group[0][1]["is_update"]=="True"]
                    if not updates:
                        f["no_update_mark"]+=1
                        continue
                    selected={s for s,_ in updates}
                    one(scores,'explicit_update_sessions',cat,selected<=covered1,selected<=covered2)
                    latest=max(selected,key=lambda i:memory.chron[i])
                    one(scores,'latest_explicit_update',cat,latest in covered1,latest in covered2)
                    predecessors=[(sid,old[t]) for sid,p in updates for t in p['original_memories']]
                    if not predecessors or any(not row for _,row in predecessors):
                        f["missing_predecessor"]+=1
                        continue
                    if any(len(row)!=1 for _,row in predecessors):
                        f["ambiguous_predecessor"]+=1
                        continue
                    if any(memory.chron[row[0]]>=memory.chron[sid] for sid,row in predecessors):
                        f["predecessor_not_earlier"]+=1
                        continue
                    earlier={row[0] for _,row in predecessors}
                    chain=earlier|selected
                    one(scores,'predecessor_and_update',cat,chain<=covered1,chain<=covered2)
                    if earlier<=covered1 and not selected<=covered1:
                        one(scores,'missing_later_context',cat,False,selected<=covered2)
        assert index==3467 and not saved.read()
    report=dict(status=dict(gaps),exclusions=eligible,metrics=scores,
                extra_bytes=dict(min=min(sizes),max=max(sizes),mean=round(statistics.mean(sizes),3)),
                frozen_output_sha256=digest)
    Path(target).write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(gaps,report["extra_bytes"])
    for name,row in scores.items():
        print(name,[tuple(row[cat][k] for k in ('before','after','total','lost')) for cat in ('all','Dynamic Update','Basic Fact Recall')])


if __name__=="__main__":
    run()

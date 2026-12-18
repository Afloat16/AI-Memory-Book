"""Identify ambiguous repeated turns using extremal ordered alignments."""
import gzip,json
from collections import Counter
from pathlib import Path
from continuation import Continuation
from histories import load, retrieve, stamp
from score import pairs,subsequence


def positions(needle, haystack):
    left, right = [], []
    first=-1
    for message in needle:
        first=haystack.index(message,first+1)
        left.append(first)
    first=-1
    backward=haystack[::-1]
    for message in needle[::-1]:
        first=backward.index(message,first+1)
        right.append(len(haystack)-1-first)
    return [(x,y) for x,y in zip(left,right[::-1],strict=True)]


def run():
    index=0
    counts=Counter()
    with gzip.open("private.gz","rt") as f:
        for sessions in load():
            original={stamp(s):[(m["role"],m["content"]) for m in s["dialogue"]] for s in sessions}
            for session in sessions:
                for _ in session.get("questions",[]):
                    a,b=pairs(retrieve(index).split("\n")),pairs(json.loads(next(f)))
                    uncertain=0
                    for d,original_lines in a.items():
                        spans=positions(original_lines,original[d])
                        uncertain+=sum(lo!=hi for lo,hi in spans)
                        counts["positions"]+=len(spans)
                        stable={lo for lo,hi in spans if lo==hi}
                        extspans=positions(b[d],original[d])
                        if not stable<={lo for lo,hi in extspans if lo==hi}:
                            raise ValueError("unambiguous input source no longer fixed")
                        counts["fixed_positions_retained"]+=len(stable)
                        for role,_ in original_lines:counts[role]+=1
                        assert subsequence(original_lines,b[d])
                    counts["queries_with_multiple_alignments"]+=int(uncertain>0)
                    counts["ambiguous_positions"]+=uncertain
                    index+=1
    assert index==3467 and counts["fixed_positions_retained"]+counts["ambiguous_positions"]==counts["positions"]
    Path("alignment.json").write_text(json.dumps(counts,indent=2,sort_keys=True)+"\n")
    print(counts)


if __name__=="__main__":
    run()

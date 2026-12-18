"""Produce extra excerpts and commit to the output before evidence scoring."""
from continuation import Continuation
from histories import load, retrieve, stamp
from hashlib import sha256
import gzip,json,os


def make():
    digest=sha256()
    index=0
    with gzip.open("private.gz","xt",encoding="utf8",compresslevel=1) as f:
        for group,sessions in enumerate(load()):
            dates=list(map(stamp,sessions))
            messages=[[[m["role"],m["content"]] for m in s["dialogue"]] for s in sessions]
            memory=Continuation(dates,[[dict(role=r,content=t) for r,t in row] for row in messages])
            for session in sessions:
                for q in session.get("questions",[]):
                    lines=retrieve(index).split("\n")
                    updated=memory.extend(q["question"],lines)
                    raw=json.dumps(updated,ensure_ascii=False,separators=(",",":"))+"\n"
                    f.write(raw)
                    digest.update(raw.encode())
                    index+=1
            print(group+1,index,flush=True)
    assert index==3467
    print("output",digest.hexdigest())


if __name__=="__main__":
    os.umask(0o077)
    make()

"""Ablation: use identical extra byte budget for reverse-chronological user turns."""
from hashlib import sha256
import gzip
import json
import os

from continuation import Continuation
from histories import load, retrieve, stamp


def add_recent(memory, lines, allowance=10000):
    kept,_=memory.decode(lines)
    present={sid for sid,_ in kept}
    used=0
    for key in sorted(memory.users, key=lambda k: (-memory.chron[k[0]],-k[1])):
        if key in kept:
            continue
        sid,_=key
        extra=memory.sizes[key]+(memory.overhead[sid]+1 if sid not in present else 0)
        if used+extra<=allowance:
            kept.add(key)
            present.add(sid)
            used+=extra
        if allowance-used<10:
            break
    return memory.render(kept)


def make():
    os.umask(0o077)
    digest=sha256()
    index=0
    with gzip.open("recent.gz","xt",encoding="utf8",compresslevel=1) as f:
        for sessions in load():
            memory=Continuation(list(map(stamp,sessions)),[s["dialogue"] for s in sessions])
            for session in sessions:
                for _ in session.get("questions",[]):
                    lines=retrieve(index).split("\n")
                    updated=add_recent(memory,lines)
                    raw=json.dumps(updated,ensure_ascii=False,separators=(",",":"))+"\n"
                    f.write(raw)
                    digest.update(raw.encode())
                    index+=1
    if index!=3467:
        raise ValueError("incomplete split")
    print(digest.hexdigest())


if __name__=="__main__":
    make()

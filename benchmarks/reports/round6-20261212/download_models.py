"""Download only the five pinned model files; verify exact bytes before inference."""
import hashlib,json,sys,urllib.request
from pathlib import Path
freeze=json.loads(Path(sys.argv[1]).read_bytes()); root=Path(sys.argv[2]);root.mkdir(parents=True)
for group,info in freeze["models"].items():
    files=info["files"]
    if isinstance(files,dict): items=[(k,v["source"],v) for k,v in files.items()]
    else: items=[(v["path"],v["path"],v) for v in files]
    for dest,source,pin in items:
        p=root/group/dest;p.parent.mkdir(parents=True,exist_ok=True)
        url="https://huggingface.co/"+info["repository"]+"/resolve/"+info["revision"]+"/"+source
        h=hashlib.sha256();n=0
        with urllib.request.urlopen(url,timeout=120) as resp,p.open("xb") as f:
            while True:
                b=resp.read(1024*1024)
                if not b: break
                n+=len(b)
                if n>pin["bytes"]: raise ValueError("Oversized model")
                h.update(b);f.write(b)
        if n!=pin["bytes"] or h.hexdigest()!=pin["sha256"]:raise ValueError("Model mismatch "+dest)
        print(json.dumps({"group":group,"path":dest,"bytes":n,"sha256":h.hexdigest()}),flush=True)
    if group=="reranker":(root/group/"manifest.json").write_text(json.dumps(info,indent=2)+"\n")

"""Acquire only public, revision-pinned model files; never run inference."""
import argparse, concurrent.futures, hashlib, json, urllib.request
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--catalog',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args(); catalog=json.loads(a.catalog.read_bytes()); root=a.output
    if root.is_symlink(): raise ValueError('Symlink output root')
    root.mkdir(parents=True,exist_ok=True)
    items=[]
    for model in catalog['models']:
        for dest,pin in model['files'].items():
            items.append(dict(group=model['directory'],dest=dest,source=pin.get('source',dest),bytes=pin['bytes'],sha256=pin['sha256'],repository=model['repository'],revision=model['revision']))
    model=catalog['embedding']
    for pin in model['files']:
        items.append(dict(group='embedding',dest=pin['path'],source=pin['path'],bytes=pin['bytes'],sha256=pin['sha256'],repository=model['repository'],revision=model['revision']))
    def download(item):
        target=root/item['group']/item['dest']
        if target.is_symlink(): raise ValueError('Symlink model file')
        target.parent.mkdir(parents=True,exist_ok=True)
        url='https://huggingface.co/'+item['repository']+'/resolve/'+item['revision']+'/'+item['source']
        if target.exists():
            data=target.read_bytes()
            if len(data)!=item['bytes'] or hashlib.sha256(data).hexdigest()!=item['sha256']: raise ValueError('Existing model differs: '+str(target))
        else:
            temporary=target.with_name(target.name+'.part')
            count=0; digest=hashlib.sha256()
            with urllib.request.urlopen(url,timeout=120) as response, temporary.open('xb') as out:
                while True:
                    chunk=response.read(1024*1024)
                    if not chunk: break
                    count+=len(chunk)
                    if count>item['bytes']: raise ValueError('Oversized model')
                    out.write(chunk);digest.update(chunk)
            if count!=item['bytes'] or digest.hexdigest()!=item['sha256']: raise ValueError('Model identity differs: '+str(target))
            temporary.rename(target)
        print(json.dumps(dict(group=item['group'],path=item['dest'],bytes=item['bytes'],verified=True)),flush=True)
        return dict(item,url=url)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool: receipts=list(pool.map(download,items))
    for model in catalog['models']:
        manifest={k:v for k,v in model.items() if k not in ('name','directory')}
        path=root/model['directory']/'manifest.json';data=json.dumps(manifest,indent=2)+'\n'
        if path.exists() and path.read_text()!=data:raise ValueError('Existing manifest differs')
        if not path.exists():path.write_text(data)
    output=root/'download-receipt.json'
    data=json.dumps({'catalogSha256':hashlib.sha256(a.catalog.read_bytes()).hexdigest(),'files':receipts,'modelInferenceCalls':0},indent=2)+'\n'
    with output.open('x') as out:out.write(data)
    print(json.dumps({'status':'MODELS_VERIFIED_NO_INFERENCE','files':len(receipts),'bytes':sum(x['bytes'] for x in receipts)}))
if __name__=='__main__':main()

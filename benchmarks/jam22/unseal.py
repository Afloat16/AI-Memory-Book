"""Decode only the precommitted payload. No model credentials in this phase."""
import base64
import gzip
import hashlib
import io
from pathlib import Path
import subprocess

parts = sorted(Path('input').glob('jam22-*.b64'))
if not parts or sum(p.stat().st_size for p in parts) > 1500000:
    raise ValueError('unexpected size')
cipher = base64.b64decode(b''.join(p.read_bytes() for p in parts), validate=True)
compressed = subprocess.run(['openssl','cms','-decrypt','-binary','-inform','DER',
                             '-inkey','recipient.key'],input=cipher,check=True,
                            stdout=subprocess.PIPE).stdout
with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as f:
    data = f.read(530165)
if hashlib.sha256(data).hexdigest() != '270ac825b4d366353316b64ff7578ef5b863da3868745a61aaa222246dce4d9b':
    raise ValueError('unexpected payload')
Path('judge.jsonl').write_bytes(data)
Path('recipient.key').unlink()

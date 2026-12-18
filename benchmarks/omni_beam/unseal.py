"""Decode only the precommitted payload. No model credentials in this phase."""
import base64
import gzip
import hashlib
import io
from pathlib import Path
import subprocess

parts = sorted(Path('input').glob('beam-23-*.b64'))
if not parts or sum(p.stat().st_size for p in parts) > 5600000:
    raise ValueError('unexpected size')
cipher = base64.b64decode(b''.join(p.read_bytes() for p in parts), validate=True)
compressed = subprocess.run(['openssl','cms','-decrypt','-binary','-inform','DER',
                             '-inkey','recipient.key'],input=cipher,check=True,
                            stdout=subprocess.PIPE).stdout
with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as f:
    data = f.read(314180)
if hashlib.sha256(data).hexdigest() != '60628c399785a14d27f5f15655791503a5dd9ff1b768332c09b6c702d4c1f06e':
    raise ValueError('unexpected payload')
Path('initial.json').write_bytes(data)
Path('recipient.key').unlink()

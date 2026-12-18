"""Decode only the precommitted payload. No model credentials in this phase."""
import base64
import gzip
import hashlib
import io
from pathlib import Path
import subprocess

parts = sorted(Path('input').glob('ama20-*.b64'))
if not parts or sum(p.stat().st_size for p in parts) > 1500000:
    raise ValueError('unexpected size')
cipher = base64.b64decode(b''.join(p.read_bytes() for p in parts), validate=True)
compressed = subprocess.run(['openssl','cms','-decrypt','-binary','-inform','DER',
                             '-inkey','recipient.key'],input=cipher,check=True,
                            stdout=subprocess.PIPE).stdout
with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as f:
    data = f.read(7022648)
if hashlib.sha256(data).hexdigest() != 'f3a0569aacccc460173dc4a26abd6b507e21ce67cf7b6eea1a7c31ffb0364e99':
    raise ValueError('unexpected payload')
Path('prompts.json').write_bytes(data)
Path('recipient.key').unlink()

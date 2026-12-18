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
    data = f.read(709648)
if hashlib.sha256(data).hexdigest() != 'eb1a3036223748d6e5498a18ebebd8a0a2a01fa68bdf92b70322df9532d1d5bb':
    raise ValueError('unexpected payload')
Path('initial.json').write_bytes(data)
Path('recipient.key').unlink()

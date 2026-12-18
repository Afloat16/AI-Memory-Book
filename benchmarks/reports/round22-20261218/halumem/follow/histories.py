from pathlib import Path
from datetime import datetime
import json
import hashlib
import re

def load():
    data=Path('../input/HaluMem-Medium.jsonl').read_bytes()
    assert hashlib.sha256(data).hexdigest()=='486fbc130a5c8781a2af27ffa508a1d7855245137aa449c193ac4d29c45634e7'
    for line in data.splitlines():
        # Discard all answer fields before any task logic.
        user=json.loads(line,object_pairs_hook=lambda pairs:{k:v for k,v in pairs if k not in ('answer','persona_info')})
        yield user['sessions']

def stamp(s):
    return datetime.strptime(s.get('end_time',s.get('start_time','')).strip(),'%b %d, %Y, %H:%M:%S').strftime('%Y/%m/%d (%a) %H:%M')

def retrieve(index):
    text=Path(f'../replica/prompts/{index:04}.txt').read_text()
    _, context = text.split('Conversation memories:\n\n',1)
    raw=context.split('\n\nQuestion:',1)[0].rstrip()
    return raw

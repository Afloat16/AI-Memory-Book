"""Publish only an encrypted package of generated predictions, separate from usage."""
import json
from pathlib import Path
import subprocess

files=sorted(Path('results').glob('*.json'))
if not files:
    raise SystemExit('No answers')
data=b''.join(f.read_bytes()+b'\n' for f in files)
for line in data.splitlines():
    row=json.loads(line)
    if set(row)!={'episode_id','question_uuid_list','answer_list','llm_as_judge_score_list'}:
        raise ValueError('Unexpected payload')
subprocess.run(['openssl','cms','-encrypt','-binary','-aes-256-cbc','-outform','DER','-out','predictions.cms',str(Path(__file__).with_name('receipt.crt'))],input=data,check=True)
print('DONE',len(files))

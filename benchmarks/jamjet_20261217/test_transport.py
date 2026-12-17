"""Synthetic integration test. No service calls, no real references or secrets."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
import paid
import score


class Fake:
    def __init__(self, host, timeout):
        assert host == 'api.openai.com'
    def request(self, method, endpoint, raw, headers):
        assert method == 'POST'
        self.data = json.loads(raw)
        self.judge = endpoint == '/v1/chat/completions'
        if self.judge:
            assert self.data['model'] == paid.JUDGE
            assert 'gold' in self.data['messages'][0]['content']
        else:
            assert endpoint == '/v1/responses' and self.data['store'] is False
            assert 'gold' not in self.data['input']
    def getresponse(self):
        return self
    status = 200
    def read(self, limit):
        if self.judge:
            obj = dict(usage=dict(prompt_tokens=500,completion_tokens=2),
                       choices=[dict(message=dict(content='Yes'))])
        else:
            obj = dict(usage=dict(input_tokens=15000,output_tokens=600),
                       output=[dict(content=[dict(type='output_text',text='answer')])])
        return json.dumps(dict(model=self.data['model'],**obj)).encode()
    def close(self):
        pass


class Protocol(unittest.TestCase):
    def test_two_stages(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {},clear=True):
            cwd = os.getcwd()
            os.chdir(folder)
            try:
                Path('inputs.jsonl').write_text((json.dumps(dict(history=['text ' * 4000],question='q'))+'\n')*500)
                Path('references.jsonl').write_text(''.join(json.dumps(dict(
                    question='q', question_type='single-session-user', answer='gold',
                    question_id=str(i)))+'\n' for i in range(500)))
                Path('source.json').write_text('synthetic')
                with patch.object(paid.http.client,'HTTPSConnection',Fake), redirect_stdout(StringIO()):
                    for phase, action in (('read','prepare'),('judge','summarize')):
                        with patch.dict(os.environ,{'OPENAI_API_KEY':'synthetic'}):
                            paid.run(phase)
                        score.main(action)
                report=json.loads(Path('report.json').read_bytes())
                self.assertEqual(report['correct'],500)
                self.assertEqual(report['total'],500)
                self.assertEqual(len(report['outcomes']),500)
                self.assertEqual(json.loads(Path('read-meter.json').read_bytes())['reserved_or_spent'],9000000)
                self.assertEqual(json.loads(Path('judge-meter.json').read_bytes())['reserved_or_spent'],38500)
                self.assertNotIn('gold', Path('report.json').read_text())
            finally:
                os.chdir(cwd)


if __name__ == '__main__':
    unittest.main()

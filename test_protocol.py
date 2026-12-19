"""Guard official submissions, threshold logic and the public evidence trail."""
import json
import tempfile
import unittest
from pathlib import Path
from design import BASE
from invite import PROVIDERS, payload, BRIEF
from submissions import editable, locked, digest, correction_prompt
from retry_empty import allowance
from scoring import decide


class ProtocolTests(unittest.TestCase):
    def test_default_requests(self):
        for _,host,model in PROVIDERS.values():
            body = payload(model,BRIEF)
            self.assertEqual(set(body),{'model','messages','stream'})
            self.assertEqual(body['messages'],[dict(role='user',content=BRIEF)])

    def sample(self,folder,design,finish='stop'):
        _,host,model = PROVIDERS['deepseek']
        sample = dict(requested=model,endpoint='https://'+host+'/chat/completions',
                      finish=finish,prompt_sha256=digest(BRIEF),end='2026-12-19',
                      content=json.dumps(design) if design is not None else '')
        (folder/'deepseek.json').write_text(json.dumps(sample),encoding='utf8')
        return sample

    def test_no_resampling(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            self.sample(folder,BASE)
            self.assertEqual(locked('deepseek',folder),BASE)
            with self.assertRaises(ValueError):
                allowance('deepseek',folder)
            self.sample(folder,BASE,'length')
            with self.assertRaises(ValueError):
                allowance('deepseek',folder)
            self.sample(folder,None,'length')
            self.assertEqual(allowance('deepseek',folder),{'max_tokens':393216})

    def test_corrections(self):
        with self.assertRaises(ValueError):
            editable(BASE)
        clash = {**BASE,'arm':['S',22,38,48,38,26]}
        self.assertEqual(editable(clash),[('arm',1)])
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            doc = self.sample(folder,clash)
            doc.update(content=json.dumps(BASE),prompt_sha256=digest(correction_prompt(clash)))
            fix = folder/'deepseek.fit.json'
            fix.write_text(json.dumps(doc),encoding='utf8')
            self.assertEqual(locked('deepseek',folder),BASE)
            doc['content'] = json.dumps({**BASE,'pivot':['S',18]})
            fix.write_text(json.dumps(doc),encoding='utf8')
            with self.assertRaises(ValueError):
                locked('deepseek',folder)

    def test_tie(self):
        rows = [dict(name=k,worst_mm=v,status=q) for k,v,q in [
            ('a',1.,'eligible'),('b',1.02,'eligible'),('c',1.021,'eligible'),
            ('d',.1,'excluded'),('e',.001,'review')]]
        self.assertEqual(decide(rows),['a','b'])
        self.assertEqual(decide(rows[3:]),[])

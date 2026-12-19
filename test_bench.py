"""Offline invariants. No paid API calls."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import json

from design import BASE, parse, fit, mesh, properties
from invite import payload, PROVIDERS, BRIEF
from repair import allowed
from cad import write_obj
from solve import simulate


class Rules(unittest.TestCase):
    def test_empty_only(self):
        from retry_empty import allowance
        from hashlib import sha256
        with TemporaryDirectory() as temp:
            folder=Path(temp)
            for key,(_,host,model) in PROVIDERS.items():
                doc=dict(finish='length',end='done',requested=model,
                         endpoint=f'https://{host}/chat/completions',content='',
                         prompt_sha256=sha256(BRIEF.encode()).hexdigest())
                path=folder/f'{key}.json'
                path.write_text(json.dumps(doc))
                self.assertTrue(allowance(key,folder))
                for changes in ({'content':'{}'},{'finish':'stop'},{'end':None}):
                    path.write_text(json.dumps(doc|changes))
                    with self.assertRaises(ValueError):
                        allowance(key,folder)

    def test_only_required_parameters(self):
        for key,host,model in PROVIDERS.values():
            self.assertEqual(payload(model,BRIEF),dict(model=model,stream=True,
                             messages=[{'role':'user','content':BRIEF}]))

    def test_reply(self):
        s=json.dumps(dict(BASE,note='说明'*2000))
        self.assertEqual(parse('方案\n'+s)['note'],'说明'*2000)
        with self.assertRaises(ValueError):
            parse(s+s)
        with self.assertRaises(ValueError):
            parse(json.dumps(dict(BASE,t=True)))

    def test_lock_and_fit(self):
        for t in (4,12):
            for h in (24,64):
                d=dict(BASE,t=t,heights=[h]*5)
                self.assertEqual(fit(d)['interference'],[])
                with self.assertRaises(ValueError):
                    allowed(d)
        self.assertEqual(allowed(dict(BASE,t=13)),(set(),True))
        self.assertEqual(allowed(dict(BASE,heights=[50,70,40,55,14])),({1,4},False))

    def test_mesh(self):
        for r in [1,2,3]:
            m=mesh(BASE,r)
            self.assertEqual(len(m.bricks()),360*r**3)
            self.assertAlmostEqual(sum(m.weights.values()),1)
            self.assertAlmostEqual(sum(w*m.xy[i][0] for i,w in m.weights.items()),160)
            self.assertTrue(set(m.fixed).isdisjoint(m.weights))
            self.assertTrue(all(m.xy[i][1]>=0 for i in m.weights))
            for a,b,c in m.triangles():
                x,z=m.xy[a]
                y,w=m.xy[b]
                p,q=m.xy[c]
                self.assertGreater((y-x)*(q-z)-(w-z)*(p-x),0)
        self.assertAlmostEqual(properties(BASE)['mass_g'],(180*50-math.pi*8.2**2)*20*7.85/1000)
        with TemporaryDirectory() as td:
            write_obj(BASE,Path(td)/'demo.obj')

    def test_separation(self):
        # Exact uniaxial extension at nu=0. Threshold is exceeded above 500 N.
        f=simulate([[0,0],[10,0],[10,10],[0,10]],[[0,1,2],[0,2,3]],[0,1],
                   {2:.5,3:.5},1,210000,0,75)
        self.assertEqual(f['separation_N'],750)
        self.assertEqual(f['frames'][-1]['status'],'separated')


if __name__=='__main__':
    unittest.main()

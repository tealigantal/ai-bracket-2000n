"""Evidence invariants in addition to the frozen protocol tests. No API or CCX calls."""
from dataclasses import replace
import unittest

import numpy as np

from audit import check_record, check_surface, overload_rows
from bench import ROOT, OFFICIAL, Assembly, entry, read, schemes, staircase, summarize
from material_checks import designs
from clearance import comparison, summarize as local_preloads
from peak_contact import evaluate as check_peak
from solver import Step
from design import quote
from geometry import boundary
from offset import series
from reconnect import eligible
from reverse_hold import reverse
from scoring import check_job
from submissions import verify_protocol


class EvidenceTests(unittest.TestCase):
    def test_locked_entries(self):
        verify_protocol()
        for name in OFFICIAL:
            folder = ROOT/'results'/name
            d = entry(name)
            self.assertEqual(read(folder/'design.json')['design'],d)
            public = read(folder/'design.json')['bill']
            cost = quote(d)
            self.assertEqual(public['points'],cost['points'])
            self.assertAlmostEqual(public['metal_g'],cost['metal_g'],places=8)
            self.assertFalse((ROOT/'entries'/(name+'.fit.json')).exists())
            self.assertFalse((ROOT/'entries'/(name+'.retry.json')).exists())

    def test_independent_transport_loss(self):
        old = read(ROOT/'entries/transport/qwen.json')
        new = read(ROOT/'entries/qwen.json')
        for key in ('requested','endpoint','prompt_sha256'):
            self.assertEqual(old[key],new[key])
        self.assertEqual(old['finish'],'interrupted')
        self.assertEqual(eligible('qwen',ROOT/'entries/transport'),ROOT/'entries/transport/qwen.json')
        with self.assertRaises(ValueError):
            eligible('qwen')
        self.assertEqual(old['content'],'')
        self.assertNotIn('retry_parameters',new)
        self.assertEqual(new['finish'],'stop')
        self.assertTrue(new['content'])

    def test_supplement_only_changes_offset(self):
        self.assertEqual(series(),[replace(s,offset=35) for s in staircase()])
        self.assertNotIn('offset',schemes())
        self.assertEqual([s.seconds for s in reverse()],[1,5,1]*4)
        z = read(ROOT/'results/supplement/qwen/offset-1.json')
        rows = overload_rows(z)
        self.assertEqual([v['N'] for v in rows],list(range(2000,5001,500)))
        for row,level in zip(rows,z['summary']['levels']):
            self.assertAlmostEqual(row['zero_force_mm']-z['states'][1]['patch_mm'][2],
                                   level['residual_mm'],places=9)

    def test_all_three_points(self):
        for name in OFFICIAL:
            for case in ('centre','left','right'):
                job = read(ROOT/'results'/name/(case+'-2.json'))
                self.assertEqual(check_job(job),[])
                self.assertAlmostEqual(job['summary']['output_N'],8000,delta=.01)
                self.assertEqual(job['states'][3]['seconds'],5)

    def test_surface_and_history_detect_corruption(self):
        m = Assembly(entry('reference'),2)
        p = ROOT/'results/checks/reference'
        z = read(p/'centre-2.json')
        raw = read(p/'fields/centre.json')
        geo,owner,nodes = boundary(m,with_nodes=True)
        self.assertEqual(len(geo['parts']),6)
        self.assertEqual(len(geo['faces']),len(owner))
        np.testing.assert_allclose(geo['xyz'],m.xyz[nodes],atol=5.1e-6)
        ids = np.unique(owner)
        self.assertEqual(check_surface(m,ids,z,raw,'centre'),2)
        self.assertFalse(check_record(m,z,*schemes()['centre']))
        raw['states']['hold1']['mises_x10'][0] += 1000000
        with self.assertRaisesRegex(ValueError,'surface maximum'):
            check_surface(m,ids,z,raw,'centre')
        z['states'][3]['seconds'] = 4.9
        with self.assertRaisesRegex(ValueError,'time or load'):
            check_record(m,z,*schemes()['centre'])
        z['states'][3]['seconds'] = 5.
        z['states'][3]['RF_N']['left'][0] += 1.
        with self.assertRaisesRegex(ValueError,'reaction sum'):
            check_record(m,z,*schemes()['centre'])

    def test_budget_extremes_excluded(self):
        a,b = [entry(k) for k in ('max_steel','max_premium')]
        self.assertEqual([v[1:] for v in a.values()],[v[1:] for v in b.values()])
        self.assertGreater(quote(a)['points'],100)
        self.assertGreater(quote(b)['points'],quote(a)['points'])
        for level in (1,2):
            for case in ('reference','edge'):
                first,second = [read(ROOT/'results/checks'/name/f'{case}-{level}.json')
                                for name in ('max_steel','max_premium')]
                self.assertNotEqual(first['input_sha256'],second['input_sha256'])
                self.assertEqual(first['summary']['peak_mm'],second['summary']['peak_mm'])
                self.assertEqual(first['states'][0]['fields'],second['states'][0]['fields'])
                self.assertFalse(check_job(first)+check_job(second))

    def test_only_the_material_changes(self):
        controls = designs()
        base = controls['ordinary']
        self.assertEqual([k for k in base if base[k]!=controls['output_only'][k]],['output'])
        first_peak = {1:[],2:[]}
        for key,d in controls.items():
            path = ROOT/'results/checks/all_sizes'/key
            record = read(path/'design.json')
            self.assertEqual(d,record['design'])
            self.assertTrue(all(d[k][1:]==base[k][1:] for k in base))
            self.assertEqual(quote(d),record['bill'])
            self.assertGreater(record['bill']['points'],100)
            self.assertFalse(record['fit']['interference'])
            for level in (1,2):
                z = read(path/f'offset-{level}.json')
                self.assertFalse(check_record(Assembly(d,level),z,series(),True))
                self.assertEqual(z['summary'],summarize(z))
                first_peak[level].append(z['summary']['levels'][0]['peak_mm'])
        for row in first_peak.values():
            self.assertLess(max(row)-min(row),1.e-6)

    def test_contact_uses_a_local_preload(self):
        root = ROOT/'results'
        full = read(root/'supplement/clearance.json')
        for level in (1,2):
            self.assertEqual(comparison(root,level),full[str(level)])
        x = read(root/'supplement/kimi/clearance-2.json')['rows'][2]
        self.assertEqual(x['gap_mm'],.05)
        q = x['probes']
        net = q['right2000']['patch_mm'][2]-q['right15']['patch_mm'][2]
        self.assertEqual(x['summary']['delta_mm']['right'],net)
        q['right15']['patch_mm'][2] += .001
        with self.assertRaisesRegex(ValueError,'mirror'):
            local_preloads(q)

    def test_peak_contact_requires_consistent_open_nodes(self):
        model = Assembly(entry('doubao'),1)
        z = read(ROOT/'results/supplement/doubao/peak-right-1.json')
        step = Step('right',5000,35)
        checked = check_peak(model,step,z)
        self.assertIn('contact',checked)
        trial = z['unilateral']['trace'][-1]
        open_id = next(i for i in range(len(model.bearings)) if i not in trial['active_ids'])
        trial['closure_mm'][open_id] = .01
        with self.assertRaisesRegex(ValueError,'contact error'):
            check_peak(model,step,z)
        trial['max_violation_mm'] = .01
        self.assertNotIn('contact',check_peak(model,step,z))

"""Separate mechanical runs, control calculations, contact updates and reused data."""
from collections import Counter
import unittest

import inventory as m


class RunInventory(unittest.TestCase):
    def test_no_replay_or_contact_iteration_in_mechanical_count(self):
        a=m.statics()
        self.assertEqual(len({r['input_id'] for r in a}),len(a))
        self.assertEqual(Counter(r['design'] for r in a if r['design_case']),Counter(dict.fromkeys(m.NAMES,40)))
        self.assertEqual(sum(r['group']=='reference' for r in a),61)
        self.assertEqual(sum(r['group']=='render_displacement' for r in a),12)
        self.assertEqual(sum(r['group']=='contact_iteration' for r in a),5)
        for row in a:
            self.assertNotIn('/fields/',row['source'])
            data=m.read(m.HERE/row['source'])
            for k in row['pointer'].split('/')[1:]:
                data=data[int(k)] if isinstance(data,list) else data[k]
            self.assertEqual(data['input_sha256'],row['input_id'])

    def test_ledger_keeps_stopped_calculations_and_step_counts(self):
        a=list(m.dynamics())
        self.assertEqual(len(a),len(list(m.FR.rglob('cases/*.csv'))))
        self.assertEqual(len(a),len(set(row['input_id'] for row in a)))
        self.assertEqual(set(x['design'] for x in a),set(m.NAMES))
        self.assertTrue(all(x['design_case'] for x in a))
        k=m.counts(a)
        self.assertEqual(k['limited'],sum(x['stop'] in ('contact_search','numerical_limit') for x in a))
        self.assertGreater(k['limited'],0)
        origin=next(x for x in a if x['source']=='results/fracture/cases/doubao-centre-main.json')
        self.assertEqual(origin['last_step'],1746176)
        self.assertLess(abs(origin['last_step']*origin['step_ms']-86),.2)
        self.assertEqual(k['steps'],sum(row['last_step'] for row in a))
        self.assertEqual(k['dynamic'],k['cases'])

"""Invariants on every run. CCX decks use identical canonical units across languages."""
import json
import math
import unittest
from pathlib import Path
import numpy as np

from design import BASE, parse, presets, quote, profile, amounts, validate
from mechanism import fit, travel, station, SWING
from mesh import Assembly
from solver import cycle, low_force, Step, deck
import elastic


class DesignTests(unittest.TestCase):
    def test_catalogue(self):
        for name,d in presets().items():
            self.assertEqual(parse(json.dumps(d)),d)
            report = fit(d)
            self.assertEqual(report['interference'],[])
        self.assertLess(quote(BASE)['points'],100)
        self.assertEqual(quote(BASE)['points'],81.29)
        self.assertGreater(quote(presets()['max_steel'])['points'],100)
        self.assertGreater(quote(presets()['max_premium'])['points'],100)
        self.assertEqual(quote(presets()['reinforced'])['points'],91.08)
        self.assertEqual(fit({**BASE,'arm':['S',22,38,48,38,26]})['interference'],['fork_side'])

    def test_cost(self):
        for d in presets().values():
            _,b,a,c,e,f = d['arm']
            _,t,u,v,w = d['cheeks']
            p = d['pad'][1]
            gross,net = amounts(d)
            self.assertAlmostEqual(gross['arm'],b*(55.5*a+89*c+73.5*e+60*f+60*(30-p)))
            self.assertAlmostEqual(gross['cheeks'],2*t*(22.5*u+41*v+54.5*w))
            self.assertAlmostEqual(net['pad'],6600*p)
            self.assertGreater(gross['arm'],net['arm'])

    def test_unique(self):
        with self.assertRaises(ValueError):
            parse(json.dumps(BASE)*2)
        with self.assertRaises(ValueError):
            parse('{"arm":1,"arm":2}')
        with self.assertRaises(ValueError):
            validate({**BASE,'pivot':['Q',30]})

    def test_stroke(self):
        k = travel(BASE)
        self.assertEqual(len(k['pre']),5)
        self.assertEqual(k['pre'][-1]['returned_mm'],0)
        self.assertAlmostEqual(station(SWING)['travel_mm'],600*math.sin(SWING))
        for s in k['operating_points']:
            self.assertAlmostEqual(s['foot_N']*300,s['output_N']*75*math.cos(
                math.radians(s['degrees']))+s['return_Nmm'])

    def test_protocol(self):
        steps = cycle(1500)
        self.assertEqual(sum(s.seconds for s in steps if s.phase.startswith('hold')),25.)
        self.assertEqual([s.normal for s in steps],[0,15]+[1500,1500,0]*5+[15])
        self.assertEqual(len(low_force()),12)


class MeshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Assembly(BASE,1)

    def test_volume(self):
        for d in [BASE,presets()['light'],presets()['max_premium']]:
            m = Assembly(d,1)
            self.assertEqual(len(m.hex),1848)
            self.assertLess(max(map(abs,m.vol_error.values())),.03)
            self.assertEqual(set(m.group),{'pad','arm','left','right','pivot','output'})
            self.assertGreater(min(m.vol),0)

    def test_mpc(self):
        for eq in self.m.equations:
            rotation = sum(np.cross(self.m.xyz[i-1],np.eye(3)[j-1])*w for i,j,w in eq)
            translation = sum(np.eye(3)[j-1]*w for i,j,w in eq)
            self.assertLess(np.linalg.norm(rotation),2.e-8)
            self.assertLess(np.linalg.norm(translation),1.e-10)

    def test_independent_loads(self):
        for off in (-35,0,35):
            loads = self.m.load(2000,off)
            np.testing.assert_allclose(sum(loads.values()),[0,0,2000])
            moments = sum(np.cross(self.m.xyz[i-1],v) for i,v in loads.items())
            np.testing.assert_allclose(moments,[2000*off,-600000,0],atol=1e-8)
        T = self.m.load(torque=15)
        np.testing.assert_allclose(sum(T.values()),0,atol=1e-8)
        np.testing.assert_allclose(sum(np.cross(self.m.xyz[i-1],v) for i,v in T.items()),
                                   [15000,0,0],atol=1e-8)
        for sign in (-1,1):
            F = self.m.load(lateral=sign*20)
            np.testing.assert_allclose(sum(F.values()),[0,20*sign,0])

    def test_incompatible_modes(self):
        # Affine displacement patch on the actual distorted solids.
        A = np.array([[.002,.001,0.],[-.001,.003,0.],[.0005,0.,-.002]])
        for ids,X,dofs,D in elastic.group_chunks(self.m):
            K,C,_ = elastic.integrate(X,D)
            U = (X@A.T).reshape(-1,24,1)
            np.testing.assert_allclose(C@U,0,atol=1.e-10)
            e = np.array([.002,.003,-.002,0.,.0005,0.])
            exact = self.m.vol[ids]*(e@D@e)
            energy = (U.transpose(0,2,1)@K@U).ravel()
            np.testing.assert_allclose(energy,exact,rtol=1.e-8)

    def test_symmetric_contact(self):
        m = self.m
        K = elastic.assemble(m)
        C = elastic.Contact(m,K)
        f = elastic.forces(m,[Step('push',20)])[:,0]
        up,a = C.solve(f,.05)
        down,b = C.solve(-f,.05)
        # Two diametral clearances contribute 2 × (4+3) × c for a rigid arm.
        delta = up[3*m.probe-1]-down[3*m.probe-1]
        self.assertLess(.69,delta)
        self.assertLess(delta,.79)
        self.assertLess(max(a['residual_ratio'],b['residual_ratio']),1.e-6)

    def test_deck(self):
        raw = deck(self.m,cycle(1500))
        self.assertEqual(raw.count(b'*END STEP'),18)
        self.assertEqual(raw.count(b'5.0,5.0,1.e-5,5.0'),5)
        self.assertNotIn(b'*PLASTIC',deck(self.m,[Step('peak',2000)],False))


if __name__ == '__main__':
    unittest.main()

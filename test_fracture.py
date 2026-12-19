"""CPU regression checks for the isolated overload branch."""
import unittest

import numpy as np

from fracture.evidence import bins,rolling
from fracture.model import interfaces,metals,nodal_mass,parts,sliding_geometry
from fracture.series import Config, travel
from fracture.topology import geometry, paths, connected


class FractureTest(unittest.TestCase):
    def test_geometry_and_mass(self):
        for name in ('doubao','qwen','deepseek','kimi'):
            m,_,_=geometry(name,2)
            links,axis,nr=sliding_geometry(m,interfaces(m))
            self.assertEqual(nr,24)
            self.assertEqual(len(axis),len(m.bearings))
            self.assertTrue(np.all(links[:len(axis),3]==0))
            self.assertTrue(np.all(m.xyz[axis[:,0],1]<m.xyz[axis[:,1],1]))
            expected=np.dot(m.vol,np.array([.00785,.0078])[parts(m)[1]])
            self.assertAlmostEqual(nodal_mass(m,parts(m)[1]).sum(),expected)
            self.assertGreater(expected,2000)
            self.assertLess(expected,2500)

    def test_one_cell_is_not_a_tear(self):
        cfg=Config('doubao',2)
        m,_,tests=geometry(cfg.name,cfg.grid)
        dead=np.zeros(len(m.cells),int)
        possible=tests['negative_z'][0]
        dead[np.flatnonzero(possible)[0]]=100
        self.assertFalse(any(paths(cfg,dead).values()))

    def test_two_ligaments(self):
        cfg=Config('kimi',2)
        m,_,tests=geometry(cfg.name,cfg.grid)
        dead=np.zeros(len(m.cells),int)
        dead[tests['negative_z'][0]]=17
        a=paths(cfg,dead)
        self.assertEqual(a['negative_z'],17)
        self.assertIsNone(a['positive_z'])
        self.assertIsNone(a['arm_span'])
        dead[tests['positive_z'][0]]=31
        a=paths(cfg,dead)
        self.assertEqual(a['arm_span'],31)
        self.assertEqual(a['positive_z'],31)
        self.assertEqual(a['shoe_free'],31)
        self.assertIsNone(a['output_pin'])

    def test_shared_vertex(self):
        cells=np.array([[0,1,2,3,4,5,6,7],[7,8,9,10,11,12,13,14]])
        self.assertTrue(connected(15,cells,[0],[14]))
        self.assertFalse(connected(15,cells[:1],[0],[14]))

    def test_ramp_and_causal_average(self):
        cfg=Config()
        t=np.linspace(0.,18.,3601)
        x=travel(t,cfg)
        self.assertEqual(x[0],0.)
        self.assertTrue(np.all(np.diff(x)>0))
        self.assertAlmostEqual(travel(12.,cfg),12.)
        self.assertAlmostEqual(x[-1],24.)
        trace=np.column_stack((t[1:],x[1:],100*x[1:],t[1:]*0,300*x[1:],-400*x[1:]))
        a=bins(trace,cfg,1.)
        f=rolling(a[:,2],10)
        self.assertAlmostEqual(f[139],1350.,places=2)
        self.assertLess(abs(a[139,2]+a[139,3]+a[139,4]),1.e-4)
        a[140:,2]=1.e8
        self.assertEqual(f[139],rolling(a[:,2],10)[139])

    def test_only_specified_parameters_vary(self):
        b=metals('base')
        for case in ('short','long','soft','hard'):
            table=metals(case)
            np.testing.assert_array_equal(table[:,0],b[:,0])
            np.testing.assert_array_equal(table[:,8],b[:,8])
            if case in ('short','long'):
                np.testing.assert_array_equal(table[:,:6],b[:,:6])
            else:
                np.testing.assert_array_equal(table[:,6:],b[:,6:])


if __name__=='__main__':
    unittest.main()

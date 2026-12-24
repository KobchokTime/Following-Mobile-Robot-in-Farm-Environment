"""Sensor-only checks for K."""
import math,unittest,base64
import numpy as np
from planner_k_motion import Grid,routes,Stall,LocalPlan
from planner_h import LocalPlan as H

class GridTests(unittest.TestCase):
    def test_ray(self):
        g=Grid([(0.,1.)])
        self.assertEqual(g.cells[18,20],2)
        self.assertEqual(g.cells[10,20],1)
        self.assertEqual(g.cells[19,20],0)
    def test_crossing_hit_wins(self):
        g=Grid([(0.,1.),(0.,4.)])
        self.assertEqual(g.cells[18,20],2)
    def test_invalid(self):
        self.assertFalse(Grid([(1.,float('inf')),(0.,-1.),(float('nan'),1.)]).cells.any())
    def test_telemetry(self):
        g=Grid([(0.,.7),(-1.,1.1),(1.,1.4)])
        b=base64.b64decode(g.packed())
        self.assertEqual(len(b),400)
        self.assertTrue(np.array_equal(g.cells.ravel(),[(v>>j)&3 for v in b for j in [0,2,4,6]]))
    def test_cost(self):
        p=np.linspace(.4,1.,18)+0j
        self.assertGreater(Grid([(0.,.5)]).score(p),Grid([(1.,.5)]).score(p))

class PlanTests(unittest.TestCase):
    def test_moving_person(self):
        g=Grid([(0.,1.32)])
        path=np.linspace(.05,1.8,18)+0j
        raw=g.packed()
        g.motion(1.73+0j,0j,.55)
        stationary=g.score(path)
        g.motion(1.73+0j,.6+0j,.55)
        self.assertLess(g.score(path),stationary)
        self.assertEqual(raw,g.packed())
    def test_other_returns_stay_fixed(self):
        g=Grid([(0.,1.32)])
        path=np.linspace(.05,1.8,18)+0j
        before=g.score(path)
        g.motion(1.73+.9j,.6+0j,.55)
        self.assertEqual(g.score(path),before)
    def test_inherits(self):
        self.assertTrue(issubclass(LocalPlan,H))
    def test_side(self):
        left,right=routes(Grid([]),1.8+.35j,2.,1,False)
        self.assertLess(left[2].imag,0.)
        self.assertGreater(right[2].imag,0.)
        self.assertGreater(left[3].real,left[2].real)
    def test_reflection(self):
        for side in [-1,1]:
            a,b=routes(Grid([]),1.4+.31j,2.,side,False)
            c,d=routes(Grid([]),1.4-.31j,2.,-side,False)
            self.assertAlmostEqual(a[2],c[2].conjugate())
            self.assertAlmostEqual(b[4],-d[4])
    def test_commit(self):
        g=Grid([(0.,.4)])
        self.assertEqual(routes(g,.65+.4j,1.8,1,True)[0][1],1)
    def test_replan_width(self):
        a=routes(Grid([]),1.45+.4j,1.8,1,False)
        b=routes(Grid([]),1.45+.4j,1.8,1,True)
        self.assertNotEqual(a[0][2],b[0][2])
class StuckTests(unittest.TestCase):
    def test_continuous(self):
        s=Stall()
        for j in range(5):self.assertFalse(s.update(j*.1,True,1.8,0))
        self.assertTrue(s.update(.5,True,1.8,0))
        self.assertTrue(s.update(.6,False,1.8,.1))
        self.assertFalse(s.update(.7,False,1.4,.1))
    def test_gap(self):
        s=Stall()
        for t in (0.,.1,.2,.3,.6,.7,.8):self.assertFalse(s.update(t,True,1.8,0))
    def test_moving_or_near(self):
        for dist,speed in [(1.4,0.),(2.,.35)]:
            s=Stall()
            for t in range(25):self.assertFalse(s.update(t*.1,True,dist,speed))


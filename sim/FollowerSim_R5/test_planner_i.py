"""Deterministic local tests for I's three additions."""
import unittest
import numpy as np
from planner_i import forecast, sight, optimize

class ForecastTests(unittest.TestCase):
    def setUp(self):
        self.history=[(i/10,1.+.05j*i) for i in range(10)]
    def test_damped_motion(self):
        q=forecast(self.history,1.,1.+.5j,1.)
        self.assertEqual(len(q),16)
        self.assertTrue(np.allclose(q.real,1.226))
        self.assertTrue(np.all(np.diff(q.imag)>0))
        self.assertLess(q[-1].imag,1.30)
        self.assertGreater(q[-1].imag,.95)
    def test_gap(self):
        self.assertTrue(np.allclose(forecast(self.history,1.5,1.+.5j,1.),1.226+.5j))
    def test_confidence(self):
        self.assertTrue(np.allclose(forecast(self.history,1.,1.+.5j,0.),1.226+.5j))
    def test_jump(self):
        self.assertTrue(np.allclose(forecast(self.history,1.,3.+.5j,1.),3.226+.5j))
class VisibilityTests(unittest.TestCase):
    def test_segment(self):
        np.testing.assert_allclose(sight(np.array([0j,0j,0j]),2+0j,np.array([1+.12j,-1,3])),[.12,1.,1.])
    def test_coincident(self):
        self.assertAlmostEqual(sight(1j,1j,1+1j),1.)
class MpcTests(unittest.TestCase):
    def score(self,y=0.,obs=None,slack=(.10,.10,.10),x=2.):
        return optimize([(.55,-.4),(.55,.4),(.20,0.)],np.array(slack),(.55,0.),0.,.35,.35,
                        np.full(16,x+1j*y),obs,.8)
    def test_reflection(self):
        a,n=self.score(.65,1.3-.38j)
        b,m=self.score(-.65,1.3+.38j)
        self.assertEqual(n,18)
        self.assertEqual(m,n)
        np.testing.assert_allclose(a,b[[1,0,2]])
        self.assertLess(a[1],a[0])
    def test_mask(self):
        a,n=self.score(slack=(.02,-.01,-.04))
        self.assertEqual(n,6)
        self.assertTrue(np.isfinite(a[0]) and np.isinf(a[1:]).all())
        a,n=self.score(slack=(-.02,-.01,-.04))
        self.assertEqual(n,0)
        self.assertTrue(np.isinf(a).all())
    def test_near_target(self):
        a,n=self.score(x=1.35)
        self.assertEqual(np.argmin(a),2)
    def test_obstacle_changes_turn_cost(self):
        a,_=self.score()
        b,_=self.score(obs=1.+.23j)
        self.assertAlmostEqual(a[0],a[1])
        self.assertGreater(b[1],b[0])


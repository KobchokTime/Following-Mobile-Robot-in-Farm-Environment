"""Deterministic, sensor-space tests for the L experiment."""
import unittest
import numpy as np
from planner_l import outlook, lane, LocalPlan, H
from identity_l import Memory

class TestPath(unittest.TestCase):
    def test_base(self):
        self.assertIs(LocalPlan.__bases__[0],H)

    def test_lane_ignores_new_or_old(self):
        self.assertIsNone(lane([(0,.9j+.9),(5,.90),(4.,-.6)],5))
        self.assertEqual(lane([(4.,.92+.2j),(4.1,1.1-.7j),(4.9,.85)],5),.92+.2j)

    def test_compensate_without_new_observation(self):
        a=Memory()
        a.trail.append((1,1+.2j))
        a.shift(-1j,.1)
        self.assertAlmostEqual(a.trail[-1][1],.2-.9j)
        self.assertEqual(a.trail[-1][0],1)

    def test_visibility(self):
        angle,cost=outlook([.5,.5],[.65,-.65],.4,.4,1.65+.65j,.3+0j,None,None)
        self.assertLess(angle[0],.60)
        self.assertGreater(angle[1],.60)
        self.assertLess(cost[0],cost[1])

    def test_blocking_ray(self):
        def shadow(obs):return outlook([.3],[0],0,0,2.,0.,obs,None)[1][0]
        self.assertGreater(shadow(.95),shadow(.95+.7j))
        self.assertEqual(shadow(2.5),shadow(None))

    def test_mirror(self):
        a=outlook([.55],[.5],.2,.4,1.7+.4j,.3-.1j,1+.2j,.8+.15j)
        b=outlook([.55],[-.5],.4,.2,1.7-.4j,.3+.1j,1-.2j,.8-.15j)
        np.testing.assert_allclose(a,b)

    def test_walked_path_cost(self):
        _,cost=outlook([.4,.4],[.28,-.28],.4,.4,1.8,.4,None,.9+.2j)
        self.assertLess(cost[0],cost[1])

    def test_recovery_needs_two_observations(self):
        m=Memory()
        m.path.extend((i*.1,1+i*.07) for i in range(20))
        m.begin(2.,1.5)
        self.assertAlmostEqual(m.forecast(2.9),3.03)
        self.assertIsNone(m.score(1.55,2.9))
        self.assertIsNone(m.score(6.,12.))
        self.assertFalse(m.confirm(2.2,7))
        self.assertFalse(m.confirm(2.3,8))
        self.assertTrue(m.confirm(2.4,8))
        self.assertEqual(len(m.path),20)

    def test_recovery_motion(self):
        m=Memory()
        m.path.append((1,2))
        m.begin(1.1,1.35)
        m.v=.7j
        m.long=.7
        p=m.forecast(3)
        self.assertGreater(p.real,2.8)
        self.assertTrue(0<p.imag<.51)
        m.shift(-1j,.1)
        self.assertAlmostEqual(m.forecast(3),(p+.226-.1)*(-1j)-.226)


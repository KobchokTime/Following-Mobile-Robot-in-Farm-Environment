"""Offline simulation O checks on synthetic measurements."""
import unittest
from types import SimpleNamespace as Obj
import numpy as np
from planner_o import LocalPlan,OcclusionMemory,breadcrumb,rollout

class TestO(unittest.TestCase):
    def test_uses_P_and_restores_memory(self):
        t=Obj(ctrl=None,integrate=None,match=None,target=1,tracks={},static={})
        t.match=lambda now:setattr(t,'mem',None)
        ctrl=LocalPlan(t,Obj(original=None))
        self.assertEqual(ctrl.arm,'P')
        t.match(2.)
        self.assertIsInstance(t.mem,OcclusionMemory)

    def test_arc_length(self):
        trail=[(.1,.20+0j),(.2,.40+0j),(.3,.60+0j),(.4,.60+.2j),(.5,.60+.4j)]
        self.assertAlmostEqual(breadcrumb(trail,.7,0.),.60+.07j)

    def test_no_join_across_loss(self):
        trail=[(.1,.2+0j),(.2,.4+0j),(.3,.6+0j),(2.,1.1+0j)]
        self.assertIsNone(breadcrumb(trail,2.25,.6))
        self.assertIsNone(breadcrumb(trail,8.,.6))

    def memory(self):
        m=OcclusionMemory()
        m.path.extend((i*.1,1.+.05*i+.2j) for i in range(20))
        m.begin(2.,1.1+0j)
        return m

    def test_forecast_capped(self):
        m=self.memory()
        self.assertAlmostEqual(m.forecast(2.9),2.45+.2j)
        self.assertEqual(m.forecast(10.),m.forecast(6.))

    def test_original_exclusions_preserved(self):
        m=self.memory()
        self.assertIsNone(m.score(m.screen,2.5))
        self.assertIsNone(m.score(m.anchor+12.,3.))
        self.assertIsNone(m.score(m.anchor,12.))
        self.assertIsNotNone(m.score(m.forecast(2.5),2.5))

    def test_forecast_rotates_with_observer(self):
        m=self.memory()
        p=m.forecast(2.7)
        m.shift(-1j,.2)
        self.assertAlmostEqual(m.forecast(2.7),(p+.226-.2)*(-1j)-.226)

    def test_mirror_rollout(self):
        a,b,z=rollout([.5,.5],[.3,-.3],.5,.5,2+0j,.45+0j,.82+0j)
        self.assertEqual(z.shape,(11,2))
        self.assertAlmostEqual(a[0],a[1]);self.assertAlmostEqual(b[0],b[1])
        np.testing.assert_allclose(z[:,0],z[:,1].conjugate())

    def test_distance_and_detour_costs(self):
        _,cost,_=rollout([.5,0.,.5],[0.,0.,.65],.5,.5,1.616+0j,.5+0j,.8+0j)
        self.assertLess(cost[0],cost[1]);self.assertLess(cost[0],cost[2])

if __name__=='__main__':unittest.main()


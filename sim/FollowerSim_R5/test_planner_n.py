"""Offline tests for the P-based N policy."""
import unittest
from types import SimpleNamespace
from planner_n import GAP, LocalPlan, anticipate, prepare, smooth
from l_variants import BaselineScore

class NTests(unittest.TestCase):
    def setup_plan(self):
        track=SimpleNamespace(ctrl=None,integrate=None,match=None,target=12,tracks={},static={})
        plan=LocalPlan(track,SimpleNamespace(original=None))
        return track,plan
    def test_P_only(self):
        tracker,plan=self.setup_plan()
        self.assertEqual(plan.arm,'P')
        self.assertIsInstance(tracker.mem,BaselineScore)

    def test_quintic_mirror(self):
        a,p=anticipate(2.8+.4j,1,.6)
        b,q=anticipate(2.8-.4j,-1,.6)
        self.assertAlmostEqual(a,-b)
        self.assertLess(a,0)
        self.assertEqual(p,[[x,-y] for x,y in q])
        self.assertEqual(p[-1],[2.8,-.255])
        self.assertTrue(all(p[i][0]<p[i+1][0] and p[i][1]>=p[i+1][1] for i in range(11)))

    def test_far_static(self):
        tracker,plan=self.setup_plan()
        obj=SimpleNamespace(last=5,v=.06,w=.35,p=2.8+.4j)
        tracker.tracks={10:obj}
        tracker.static={10:7}
        self.assertIsNone(plan.choose(5,0.))
        tracker.static[10]=8
        self.assertIsNone(plan.choose(5.1,0.))
        self.assertEqual(plan.choose(5,0.),obj.p+.226)
        self.assertEqual(plan.side,1)
        self.assertEqual(plan.stats['early_lock'],1)

    def test_reject_moving_and_target(self):
        tracker,plan=self.setup_plan()
        obj=SimpleNamespace(last=5,v=.8,w=.35,p=2.8-.4j)
        tracker.tracks={10:obj}
        tracker.static={10:25}
        self.assertIsNone(plan.choose(5,0.))
        obj.v=0.;tracker.target=10
        self.assertIsNone(plan.choose(5,0.))

    def test_gap_no_request(self):
        for v,d,p,r in [(0,1.4,.6,.1),(.3,GAP,.6,0),(.4,1.2,0,.1),(.4,1.15,.6,.85)]:
            self.assertEqual(prepare(v,d,p,r,.3,1,.85),v)

    def test_gap_bounded(self):
        self.assertTrue(.9<GAP<1.2)
        self.assertAlmostEqual(prepare(.52,1.35,.6,.1,.2,1.,.85),.66)
        self.assertLessEqual(prepare(.8,1.45,.7,.1,.2,1.,.85),.85)

    def test_curvature(self):
        a=smooth(0.,.8,.6,.1)
        self.assertGreater(a,0)
        self.assertLess(a,.14)
        self.assertAlmostEqual(a,-smooth(0.,-.8,.6,.1))
        self.assertAlmostEqual(.11,smooth(.12,.11,.6,.1))
        self.assertEqual(smooth(0.,.2,.6,0.),0.)


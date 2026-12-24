"""Checks using synthetic scans and track observations only."""
import math
import unittest
from types import SimpleNamespace as NS
from planner_g import LocalPlan, motion, quality


class Confidence(unittest.TestCase):
    def test_confirmed(self):
        self.assertEqual(quality(.2,4,.36,.03,.04),1.)
    def test_reject_weak_cues(self):
        for obs in ((.65,8,.32,0,0),(.1,1,.4,0,0),(.2,3,.15,0,0),
                    (.2,4,.34,.67,0),(.1,4,.34,0,1.4)):
            self.assertLess(quality(*obs),.55)

class ScanMotion(unittest.TestCase):
    def test_registration(self):
        marks=[(-1.2,4.),(-.72,3.),(-.21,6.),(.45,4.2),(.93,5.2),(1.31,4.3)]
        curr=[]
        for a,r in marks:
            p=r*complex(math.cos(a),math.sin(a))-.067
            curr.append((math.atan2(p.imag,p.real)-.05,abs(p)))
        dx,z,error=motion(marks,curr,.06)
        self.assertAlmostEqual(dx,.067,delta=.002)
        self.assertAlmostEqual(z.imag,-.05,delta=.002)
        self.assertGreater(error,.004)
    def test_no_landmarks(self):
        self.assertEqual(motion([],[],.04),(.04,1+0j,None))

class Memory(unittest.TestCase):
    def setUp(self):
        self.t=NS(integrate=lambda now:None,prev=[],speed=.5,target=1,ctrl=NS(),
                  tracks={},static={})
        self.p=LocalPlan(self.t,NS(original=lambda v,w,*a,**kw:(v,w)))
        self.p.anchor=.4+.6j
        self.p.obstacle=7
    def test_search_updates_without_target(self):
        self.t.integrate(1.)
        self.assertAlmostEqual(self.p.anchor.real,.35)
        self.assertTrue(self.p.memory_only)
        self.assertGreater(self.p.risk,0.)
    def test_release_only_after_rear(self):
        for i in range(20):self.t.integrate(i/10)
        self.assertIsNotNone(self.p.anchor)
        self.t.integrate(2.)
        self.assertIsNone(self.p.anchor)
        self.assertEqual(self.p.stats['cleared'],1)
    def test_reassociate_only_non_target_stationary(self):
        self.t.tracks={k:NS(last=1.,p=.13+.60j,w=.38,v=0.) for k in (1,5)}
        self.t.static={1:10,5:5}
        self.t.integrate(1.)
        self.assertEqual(self.p.obstacle,5)
        self.assertFalse(self.p.memory_only)
    def test_moving_track_does_not_move_obstacle(self):
        self.t.tracks[7]=NS(last=1.,p=.13+.60j,w=.38,v=.7)
        self.t.integrate(1.)
        self.assertTrue(self.p.memory_only)


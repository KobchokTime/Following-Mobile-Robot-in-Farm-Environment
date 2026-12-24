import unittest
from types import SimpleNamespace
from planner_m import reserve,exit_speed,Progress,LocalPlan
from l_variants import BaselineScore

class MChecks(unittest.TestCase):
    def test_base_P(self):
        tracker=SimpleNamespace(ctrl=None,integrate=None,match=None)
        plan=LocalPlan(tracker,SimpleNamespace(original=None))
        self.assertEqual(plan.arm,'P')
        self.assertIsInstance(tracker.mem,BaselineScore)

    def test_clearance(self):
        nominal=reserve(.5+.6j,0,0,0,False)
        self.assertGreaterEqual(nominal,.60)
        for x in [(2,0,0,0,False),(.5,.7,0,0,False),(.5,0,.4,0,False),(.5,0,0,.9,False),(.5,0,0,0,True)]:
            self.assertGreater(reserve(*x),nominal)
        self.assertLess(reserve(4,.85,.8,1,True),.90)

    def test_mirror(self):
        self.assertEqual(reserve(1+.6j,.4,-.3,.5,True),reserve(1-.6j,.4,.3,.5,True))

    def test_exit_no_request(self):
        self.assertEqual(exit_speed(0,2,.5,0,.4,.2,1,.85),0)
        self.assertEqual(exit_speed(.3,1.2,.4,0,.2,.2,1,.85),.3)
        self.assertEqual(exit_speed(.2,1.34,.5,0,.8,.3,1,.85),.2)

    def test_exit_turn_limit(self):
        v=exit_speed(.4,2.,.6,.55,.5,.2,1,.85)
        self.assertGreater(v,.4)
        self.assertLessEqual(v+.211*.55,.85000001)
        self.assertLess(v,exit_speed(.4,2.,.6,0,.5,.2,1,.85))

    def test_progress(self):
        p=Progress()
        for i in range(10):self.assertFalse(p.update(i*.1,2.-.06*i,2.,.1))

    def test_stall_and_reset(self):
        p=Progress()
        for i in range(4):self.assertFalse(p.update(i*.1,.7j,2.,.01))
        self.assertTrue(p.update(.4,.7j,2.,.01))
        self.assertTrue(p.update(.5,.7j,2.,.2))
        self.assertFalse(p.update(.6,None,2.,.01))
        self.assertFalse(p.update(.7,.7j,2.,.01))

    def test_time_gap(self):
        p=Progress()
        for i in range(8):p.update(i*.1,.7j,2.,0.)
        self.assertFalse(p.update(1.1,.7j,2.,0.))
        for i in range(10):self.assertFalse(p.update(1.2+.1*i,.7j,1.45,0.))


"""Regression checks for the F drive policy in FollowerSim only."""
import unittest
from planner_f import braking, wheels, detour, close_gap, LocalPlan
import test_planner_e


class PolicyTests(unittest.TestCase):
    def test_wheel_limits(self):
        self.assertEqual(wheels(0.,0.,.82,0.,.1),(.1,.1))
        l,r=wheels(.8,.8,.85,.8,.25)
        self.assertAlmostEqual(r,.85)
        self.assertAlmostEqual(l,.85-.211*.8)

    def test_detour_pacing(self):
        self.assertAlmostEqual(detour(.85,1.28,0,.85),.59)
        self.assertAlmostEqual(detour(.85,2.1,0,.85),.85)
        self.assertLess(detour(.85,2.1,.6,.85),.75)
        self.assertEqual(detour(-.1,3.,0,.85),-.1)

    def test_delayed_stop(self):
        def gap(d):
            return braking([(.52,.0)],[.75],[0],.75,.75,d,1.)[0]
        self.assertGreater(gap(0),.083)
        self.assertLess(gap(.25),.083)

    def test_turn_mirror(self):
        a=braking([(.3,.35)],[.6],[.4],.38,.5,.2,1.)
        b=braking([(.3,-.35)],[.6],[-.4],.5,.38,.2,1.)
        self.assertAlmostEqual(a[0],b[0])

    def test_recovery_speed(self):
        def command(v,d,latency=.2):
            return close_gap(v,d,.59,.0,.62,latency,1.,.85)
        self.assertEqual(command(0,3.),0.)
        self.assertEqual(command(.2,1.28),.2)
        self.assertEqual(command(.2,2.),.85)
        self.assertLess(command(.2,1.57,.3),command(.2,1.57,.1))

    def test_camera_age_and_fused_measurement(self):
        b=test_planner_e.PlanTests()
        b.setUp()
        from types import SimpleNamespace as NS
        p=LocalPlan(b.t,NS(original=lambda v,w,*a,**kw:(v,w)))
        p.detour_until=5.
        def speed():return p.plan(.25,0,(2.,.2),.3)[0]
        b.t.last_cam=.1
        self.assertEqual(speed(),.25)
        b.t.last_cam=1.
        b.t.tracks[4].last=.75
        self.assertEqual(speed(),.25)
        b.t.tracks[4].last=1.
        self.assertGreater(speed(),.25)


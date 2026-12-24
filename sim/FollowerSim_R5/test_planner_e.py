"""Offline tests for the simulated E planner."""
from types import SimpleNamespace as NS
import unittest
from planner_e import LocalPlan, chase_speed, sweep, tangent


class PlanTests(unittest.TestCase):
    def test_tangent(self):
        self.assertAlmostEqual(tangent(1.5+.32j,1),-tangent(1.5-.32j,-1))
        self.assertLess(tangent(1.5+.32j,1),0)
        self.assertEqual(tangent(-.3+.4j,1),0)

    def test_rear_corner(self):
        # A point behind the chassis centre, outside a straight footprint,
        # but within the turning envelope of its rear corner.
        stop,turn=sweep([(-.576,-.04)],[0,0],[0,-.8],0,0)
        self.assertAlmostEqual(stop,.10)
        self.assertLess(turn,.083)

    def test_mirrored_scan(self):
        a=sweep([(.39,.4)],[.52],[.58],.1,.2)
        b=sweep([(.39,-.4)],[.52],[-.58],.1,-.2)
        self.assertAlmostEqual(a[0],b[0])

    def test_catch(self):
        def speed(v,dist,turn=0.):
            return chase_speed(v,dist,.61,turn,.3,.13,1.,.85)
        self.assertEqual(speed(0,3.),0)
        self.assertEqual(speed(.3,1.25),.3)
        self.assertAlmostEqual(speed(.3,3.),.85)
        self.assertLess(speed(.3,3.,.7),speed(.3,3.))
        self.assertLess(speed(.3,1.36),.5)

    def setUp(self):
        self.ctrl=NS(angular_limit=.8,scan_xy=[],v_wheels=.2,last_angular=0.,
            latency_s=.15,max_decel=1.,max_linear_speed=.85,
            obstacle_limited=lambda v,p,w:v,stopped_turn=lambda v,w,p:(v,w))
        self.t=NS(ctrl=self.ctrl,node=NS(now_sec=lambda:1.),target=4,
            last_pub=.3,last_cam=.9,tracks={4:NS(key=4,last=1.,p=1.5+.1j,w=.36,v=.5)},static={4:9})
        self.p=LocalPlan(self.t,NS(original=lambda v,w,*a,**kw:(v,w)))

    def test_stale_camera_and_edge(self):
        self.t.last_cam=.2
        self.assertEqual(self.p.plan(.2,0,(2,0),0),(.2,0))
        self.t.last_cam=.9
        self.assertEqual(self.p.plan(.2,0,(2,0),0,True),(.2,0))
        self.assertGreater(self.p.plan(.2,0,(2,0),0)[0],.2)

    def test_exclude_target_commit_side_and_release(self):
        self.assertIsNone(self.p.choose(1.,0))
        tr=self.t.tracks[5]=NS(key=5,p=1.2+.3j,last=1.,w=.37)
        self.t.static[5]=7
        self.assertIsNotNone(self.p.choose(1.,0))
        self.assertEqual(self.p.side,1)
        tr.p=-.6+.47j
        self.assertIsNotNone(self.p.choose(1.1,0))
        self.assertIsNone(self.p.choose(1.4,0))

    def test_hold(self):
        self.p.until=2.
        self.ctrl.scan_xy=[(.03,.1)]
        self.assertEqual(self.p.plan(.2,.1,(2,0),0),(0.,0.))
        self.assertEqual(self.p.stats['hold_ticks'],1)


if __name__=='__main__':unittest.main()

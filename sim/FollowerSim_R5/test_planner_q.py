"""Deterministic simulation fixtures. No hardware or movement publisher."""
import unittest
from types import SimpleNamespace as NS
import planner_q as p
import q_trace as arc_trace

class TestQ(unittest.TestCase):
    def plan(self):
        ctrl=NS(v_wheels=0.,last_angular=0.,bearing_rate=0.,latency_s=.2,max_decel=1.,
            max_linear_speed=.85,angular_limit=.8,scan_xy=[(-3.,0.),(.125,.5)],
            obstacle_limited=lambda v,*_:v,stopped_turn=lambda v,w,_:(v,w))
        tr=NS(last=1.,w=.3,v=.3+0j,p=2.+0j)
        tracker=NS(ctrl=ctrl,target=1,tracks={1:tr},last_pub=1.,last_cam=1.,
            match=lambda now:None,integrate=lambda now:None)
        plan=p.LocalPlan(tracker,NS(original=lambda *args:None))
        plan.choose=lambda now,angle:complex(.35,.67)
        plan.display={}
        plan.last=1.;plan.last_call=.9
        plan.release.block();plan.held_since=.1
        return plan
    def test_momentum(self):
        self.assertEqual(p.envelope(0.,1.,.2,1.),(.2,1.))
        lag,a=p.envelope(.8,.8,.2,1.)
        self.assertGreater(lag,.2)
        self.assertLess(a,1.)
    def test_catch(self):
        self.assertEqual(p.catch_up(.3,0.,1.21,.6,.2,.25,1.,.85),.3)
        self.assertGreater(p.catch_up(.3,0.,1.7,.6,.2,.25,1.,.85),.3)
        self.assertEqual(p.catch_up(-.1,0.,1.7,.6,.2,.25,1.,.85),-.1)
    def test_exit(self):
        left=p.exit_plan(.5+.52j,1)
        right=p.exit_plan(.5-.52j,-1)
        self.assertLess(left[0].imag,0.)
        self.assertEqual(left[0],right[0].conjugate())
        self.assertGreater(left[1].real,left[0].real)
        plan=self.plan();plan.exit_until=2.;plan.held_since=None
        plan.command(.6,0.,(2.,0.),0.,False)
        self.assertTrue(plan.extra[10]['exit'])
    def test_cap(self):
        self.assertLess(p.approach_cap(.5+.45j,.85,.8,.2,1.,.8),.5)
        self.assertEqual(p.approach_cap(2.5+.4j,.85,.5,.2,1.,.8),.85)
        self.assertEqual(p.approach_cap(.5+.45j,-.12,.1,.2,1.,.8),-.12)
    def test_buffer(self):
        self.assertGreater(p.clearance_radius(1.,.8,.9),p.clearance_radius(1.,.1,.1))
    def test_distinguish_distance_correction(self):
        plan=self.plan();plan.release.reset()
        v,w=plan.command(-.12,0.,(.7,0.),0.,False)
        self.assertLess(v,0.)
        self.assertEqual(plan.escape_count,0)
        self.assertFalse(plan.telemetry[10]['reverse'])
    def test_recovery_requires_confirm(self):
        plan=self.plan();trace=arc_trace.trace(plan)
        self.assertEqual(plan.command(.6,0.,(2.,0.),0.,False),(0.,0.))
        self.assertEqual(trace[10]['action'],'confirm')
        plan.last=1.1;plan.tracker.tracks[1].last=1.1
        self.assertEqual(plan.command(.6,0.,(2.,0.),0.,False),(-.14,0.))
        self.assertEqual(trace[11]['action'],'release')
        self.assertEqual(plan.escape_count,1)
        self.assertTrue(plan.telemetry[11]['reverse'])
    def test_no_rear_observation(self):
        plan=self.plan();plan.ctrl.scan_xy=[(.125,.50)]
        plan.command(.6,0.,(2.,0.),0.,False)
        self.assertFalse(plan.telemetry[10]['probe'])
    def test_blocked_rear(self):
        plan=self.plan();plan.ctrl.scan_xy.append((-.59,0.))
        diag=arc_trace.trace(plan)
        plan.command(.6,0.,(2.,0.),0.,False)
        self.assertTrue(plan.telemetry[10]['probe'])
        self.assertEqual(diag[10]['opts'][-1][4],'gap')
        self.assertFalse(plan.telemetry[10]['reverse'])
    def test_stale_gap_cancels_retreat(self):
        plan=self.plan();plan.last_call=.5;plan.retreat_end=1.4
        plan.command(.6,0.,(2.,0.),0.,False)
        self.assertFalse(plan.telemetry[10]['probe'])
if __name__=='__main__':unittest.main()




"""Deterministic simulation fixtures. No hardware or movement publisher."""
import unittest
from types import SimpleNamespace as NS
import planner_t as p
import q_trace as arc_trace

class TestT(unittest.TestCase):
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
        def calc(d,v=.25):
            return p.catch_time(v,.4,d,.61,.52,.23,.9,.85,.6)
        self.assertEqual(calc(1.20),(.25,None))
        self.assertEqual(calc(2.,-.14),(-.14,None))
        self.assertEqual(calc(2.,0.),(0.,None))
        v,eta=calc(2.)
        self.assertGreater(v,.61)
        self.assertLessEqual(v,.85-.211*.4)
        self.assertGreater(eta,1.)
    def test_time_grows(self):
        def eta(g):return p.catch_time(.4,0.,g,.5,.4,.2,1.,.85,.2)[1]
        self.assertGreater(eta(2.8),eta(1.9))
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
    def test_earlier_lock_only_static(self):
        plan=self.plan()
        del plan.choose
        plan.tracker.static={2:9}
        tr=NS(key=2,last=1.,p=2.82+.46j,w=.34,v=.3j)
        plan.tracker.tracks[2]=tr
        self.assertIsNone(plan.choose(1.,0.))
        tr.v=.08j
        self.assertAlmostEqual(plan.choose(1.,0.).real,3.046)
        self.assertEqual(plan.side,1)
        self.assertEqual(plan.stats['early_lock'],1)
    def test_forecast_is_separate(self):
        m=self.plan().tracker.mem
        m.path.extend([(0.,1.+0j),(.25,1.15+0j),(.5,1.3+0j)])
        m.begin(.6,.65+.2j)
        identity=m.predicted(1.)
        path=p.hidden_path(m,1.)
        self.assertEqual(len(path),3)
        self.assertGreater(path[-1].real,path[0].real)
        self.assertEqual(m.predicted(1.),identity)
        self.assertIsNone(m.score(.65+.2j,1.))
        self.assertEqual(p.hidden_path(m,5.),[])
    def test_route_cost(self):
        def route(side):return p.route_cost([.20,.58],[.0,.1*side],0.,0.,1.+.8j*side,side,2.+.1j*side,.3)
        cost,gate,dist,eta=route(1)
        self.assertLess(eta[1],eta[0])
        self.assertLess(cost[1],cost[0])
        self.assertEqual(gate,route(-1)[1].conjugate())
        p.np.testing.assert_allclose(cost,route(-1)[0])
    def test_profile(self):
        def run(v,turn,prev,dist):
            return p.curve_speed(v,turn,.55,prev,.1,dist,.65,.5,.22,1.,.85,.6)
        self.assertEqual(run(-.14,0.,.7,2.),-.14)
        self.assertEqual(run(.25,.5,.7,1.1),.25)
        self.assertLessEqual(run(.7,.7,.7,2.),.85-.211*.7)
        self.assertLessEqual(run(.7,.3,.3,2.),.386)
    def test_active(self):
        plan=self.plan()
        plan.release.reset();plan.held_since=None
        plan.choose=lambda now,angle:complex(3.,.46)
        plan.side=1;plan.key=1;plan.fix=.9;plan.streak=3
        plan.tracker.mem.path.extend([(.6,1.63+0j),(.8,1.75+0j),(1.,1.87+0j)])
        plan.command(.55,.1,(2.,0.),0.,False)
        self.assertTrue(all(plan.extra[10][k] for k in ('early','optimized','curve')))
        self.assertFalse(plan.extra[10]['lead'])
if __name__=='__main__':unittest.main()

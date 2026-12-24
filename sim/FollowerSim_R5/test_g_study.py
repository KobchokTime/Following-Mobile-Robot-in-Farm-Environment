"""Check that each switch changes only its designated mechanism."""
import unittest
from types import SimpleNamespace as NS
from g_without import ARMS,Deletion
from planner_g import LocalPlan as G

def make(arm):
    n=NS(angular_limit=.8,max_linear_speed=.85,latency_s=.2,max_decel=1.,
         scan_xy=[],v_wheels=.2,bearing_rate=0.,last_angular=0.,
         obstacle_limited=lambda v,p,w:v,stopped_turn=lambda v,w,p:(v,w))
    t=NS(ctrl=n,integrate=lambda t:None,prev=[],speed=.4,node=NS(now_sec=lambda:1.),
         tracks={3:NS(last=1.,key=3,p=2.2+.2j,w=.38,v=.6)},target=3,static={},last_cam=.9,last_pub=.3)
    s=NS(original=lambda v,w,*a,**kw:(v,w))
    return G(t,s) if arm=='G' else Deletion(t,s,arm)

class Study(unittest.TestCase):
    def test_exclusive(self):
        for bad in ('both','',('confidence_off','memory_off')):
            with self.assertRaises(ValueError):make(bad)
    def test_streak(self):
        for arm in ('G',*ARMS):
            p=make(arm)
            v,_=p.plan(.2,0,(2.,.1),.04)
            self.assertEqual(v>.2,arm=='confidence_off')
    def test_never_boost_stale(self):
        for arm in ('G',*ARMS):
            p=make(arm);p.tracker.last_cam=.05
            self.assertEqual(p.plan(.2,0,(2.,.1),.04)[0],.2)
    def test_drift(self):
        for arm in ('G',*ARMS):
            p=make(arm);p.tracker.integrate(1.)
            self.assertEqual(p.risk==0,arm=='terrain_off')
    def test_obstacle_loss(self):
        for arm in ('G',*ARMS):
            p=make(arm);t=p.tracker
            t.static[4]=10;t.tracks[4]=NS(key=4,last=1.,p=1+.43j,w=.36,v=0.)
            self.assertIsNotNone(p.choose(1.,0))
            del t.tracks[4]
            t.integrate(1.1)
            self.assertEqual(p.choose(1.1,0) is None,arm=='memory_off')
    def test_no_effect_in_clear_path(self):
        for arm in ('G',*ARMS):
            p=make(arm);p.tracker.last_pub=.95
            self.assertEqual(p.plan(.46,.07,(1.3,.05),.02),(.46,.07))


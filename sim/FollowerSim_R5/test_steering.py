"""Isolated checks for the R5 steering experiment."""
import math
import unittest
from types import SimpleNamespace
from steering import correction, landmarks, scan_yaw, Steering

class TestSteering(unittest.TestCase):
    def setUp(self):
        self.prev=[(-1.1,3.),(-.6,4.),(.35,5.),(.8,6.),(1.25,7.)]

    def rotated(self, angle, dx=.06):
        pts=[]
        for a,r in self.prev:
            x,y=r*math.cos(a)-dx,r*math.sin(a)
            pts.append((math.atan2(y,x)-angle,math.hypot(x,y)))
        return pts

    def test_signed_rotation_with_translation(self):
        for angle in (-.1,0.,.1):
            self.assertAlmostEqual(scan_yaw(self.prev,self.rotated(angle),.06,.1),angle/.1)

    def test_missing_or_inconsistent_landmarks(self):
        cur=self.rotated(.05)
        self.assertIsNone(scan_yaw(self.prev,cur[:3],.06,.1))
        self.assertIsNone(scan_yaw(self.prev,cur,.06,.25))
        self.assertIsNone(scan_yaw(self.prev,cur[:2]+self.rotated(-.05)[2:],.06,.1))
        self.assertEqual(landmarks([(.01,1.),(.5,14.)]+[(.2+i*.01,3.) for i in range(6)]),[])

    def test_outlier(self):
        self.assertAlmostEqual(scan_yaw(self.prev,self.rotated(.05)[:4]+self.rotated(-.10)[4:],.06,.1),.5)

    def test_turn_and_cap(self):
        for side in (1,-1):
            for yaw in (None,-1.,1.):
                for v in (0.,.45,.85):
                    linear,angular=correction(side*.42,side*1.2,yaw,v,side*.25,.8)
                    self.assertGreaterEqual(linear,0)
                    self.assertLessEqual(linear,min(v,.53))
                    self.assertAlmostEqual(angular,.8*side)
        self.assertEqual(correction(-.4,-1.,1.,-.1,.2,.8),(-.1,.2))
        self.assertEqual(correction(.01,0.,None,.8,.05,.8),(.8,.05))

    def test_yaw_boost_when_heading_away(self):
        _,away=correction(.2,.3,-.6,.75,.1,.8)
        _,towards=correction(.2,.3,.6,.75,.1,.8)
        self.assertGreater(away,towards)

    def test_original_guard_still_final(self):
        calls=[]
        def guard(v,w,xy,bearing,at_edge=False):
            calls.append((v,w,xy,bearing,at_edge))
            return (0.,0.)
        node=SimpleNamespace(obstacle_command=guard,v_wheels=.5,bearing_rate=.9,angular_limit=.8,bearing_limit=.7)
        sync=SimpleNamespace(now_sec=lambda:1.,scan_points=[])
        s=Steering(SimpleNamespace(controller=node,sync=sync))
        self.assertEqual(node.obstacle_command(.85,.3,(1.,.4),.5,True),(0.,0.))
        self.assertEqual(calls,[(.53,.7,(1.,.4),.5,True)])
        self.assertEqual(s.stats['matched'],0)

if __name__=='__main__':
    unittest.main()

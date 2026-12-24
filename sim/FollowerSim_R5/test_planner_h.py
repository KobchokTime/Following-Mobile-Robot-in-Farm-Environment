"""Exercise H without ROS, a detector or a physical drive."""
import unittest
from planner_h import margin, predict, Release

class MarginTests(unittest.TestCase):
    def test_parallel_and_approaching(self):
        a=margin(.5,0,0,.5)
        self.assertGreaterEqual(a,.083)
        self.assertLess(a,margin(.5,0,.4,.5))
        self.assertEqual(a,margin(.5,0,-.4,.5))
        self.assertGreater(margin(.5,.3,0,.5),a)
        self.assertGreater(margin(.5,.3,.2,.7),margin(.5,.3,.2,.1))

class PathTests(unittest.TestCase):
    def test_symmetry(self):
        a,b=predict([(.33,.4)],[.65],[.3],.45,.55,.2,1.,.4)
        u,v=predict([(.33,-.4)],[.65],[-.3],.55,.45,.2,1.,.4)
        self.assertAlmostEqual(a[0],u[0])
        self.assertAlmostEqual(b[0],v[0])
    def test_braking_after_zero(self):
        a,b=predict([(.35,0)],[0],[0],.8,.8,.2,1.,.3)
        self.assertLess(b[0],0)
        self.assertGreater(predict([(.35,0)],[0],[0],0,0,.2,1.,.3)[1][0],0.)
    def test_slow_path(self):
        gap,spare=predict([(.7,0)],[.83,.20],[0,0],.2,.2,.2,1.,.2)
        self.assertLess(spare[0],0)
        self.assertGreater(spare[1],0)
        self.assertGreater(gap[1],gap[0])
    def test_rear(self):
        gap,spare=predict([(-.576,-.04)],[0,0],[0,-.8],0,0,.2,1.,0.)
        self.assertGreater(spare[0],0)
        self.assertLess(spare[1],0)

class BrakeTests(unittest.TestCase):
    def test_two_clear_scans(self):
        r=Release()
        self.assertTrue(r.allow(0,.003))
        self.assertFalse(r.allow(.1,-.001))
        self.assertFalse(r.allow(.2,.009))
        self.assertFalse(r.allow(.3,.011))
        self.assertTrue(r.allow(.4,.012))
        self.assertTrue(r.allow(.5,.001))
    def test_no_release_after_missing_scan(self):
        r=Release()
        r.block()
        self.assertFalse(r.allow(.1,.02))
        self.assertFalse(r.allow(.5,.03))
        self.assertTrue(r.allow(.6,.02))
    def test_new_block(self):
        r=Release()
        r.block()
        self.assertFalse(r.allow(.1,.02))
        r.block()
        self.assertFalse(r.allow(.2,.02))
        self.assertTrue(r.allow(.3,.02))


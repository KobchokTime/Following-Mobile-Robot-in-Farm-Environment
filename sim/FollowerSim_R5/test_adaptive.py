"""Local observer tests without camera, weights or ROS."""
import math
import unittest
from adaptive import AdaptiveFeedforward

class ControllerTest(unittest.TestCase):
    def setUp(self):
        self.observer = AdaptiveFeedforward()
        self.ff = 0.

    def command(self, err, dt=.1, wheel=0.):
        v,self.ff = self.observer(err,self.ff,dt,1.15,.05,.85,1.4,1.,.3,1.,.2,wheel)
        self.assertTrue(-.85 <= v <= .85 and 0 <= self.ff <= 1.)
        return v

    def test_stationary(self):
        self.assertEqual(self.command(0.,0.),0.)
        for i in range(40):
            self.assertEqual(self.command(0.),0.)

    def test_matching_walker_and_reset(self):
        self.command(.14,0.,.60)
        for _ in range(32):
            v=self.command(.14,.1,.60)
        self.assertAlmostEqual(self.ff,.60,places=3)
        self.assertGreater(v,.59)
        self.command(.14,0.,.6)
        self.assertEqual(self.ff,0.)

    def test_abrupt_stop(self):
        self.command(.10,0.,.55)
        for _ in range(25):
            self.command(.10,.1,.55)
        for i in range(1,6):
            v=self.command(.10-.055*i,.1,.55)
        self.assertLessEqual(v,0.)
        self.assertLess(self.ff,.1)

    def test_no_credit_for_stationary(self):
        self.assertEqual(self.command(.08,0.,.5),0.)

    def test_bound_and_stale(self):
        self.command(0.,0.)
        self.assertEqual(self.command(5.),.85)
        self.assertLessEqual(self.command(.04,.1,.6),math.sqrt(2*(.04+.22-.12)))
        self.command(1.,.4)
        self.assertEqual(self.ff,0.)

if __name__=='__main__':
    unittest.main()


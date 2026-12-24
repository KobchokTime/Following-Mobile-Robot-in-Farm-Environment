"""Sensor-only unit and integration checks for the in-memory tracker."""
import math, unittest
import monte as m
from rough_fusion import ScanTrack,annotate,groups,same_box

class TrackingTests(unittest.TestCase):
    def setUp(self):
        m.b.worker_start('straight',dict(m.b.DEFAULT,**m.CONTROL),True,m.SYNC)
        self.bus=m.b.trial.bus
        self.tracker=ScanTrack(self.bus.sync)

    def tick(self,step,visible=True,cluster=True,colour=128):
        ranges=[math.inf]*720
        if cluster:ranges[340:381]=[.84]*41
        obs=annotate([[232,1,408,472,820]],[[320,240,4,colour,colour,1000]+[0]*47]) if visible else []
        self.bus.tick(step*2,ranges,obs)

    def test_duplicates(self):
        a=[243,84,369,473,521]
        b=[213,0,367,468,264]
        self.assertTrue(same_box(a,b))
        self.assertFalse(same_box(a,[350,84,478,473,520]))
        boxes=annotate([b,a],[[290],[306]])
        self.assertEqual([(o[0],o.duplicate) for o in boxes],[(306,False),(290,True)])

    def test_post(self):
        self.assertEqual(list(groups([(i*.009,.88) for i in range(7)])),[])

    def test_no_lidar_lock_without_camera(self):
        for i in range(25):self.tick(i,False)
        self.assertEqual(self.bus.nf,0)

    def test_mask_then_expiry(self):
        self.tick(0)
        for i in range(1,41):self.tick(i,False)
        self.assertFalse(self.bus.controller.stale_stopped)
        for i in range(41,60):self.tick(i,False)
        self.assertTrue(self.bus.controller.stale_stopped)
        self.assertFalse(self.bus.sync.gate.locked)

    def test_reacquire_requires_two_frames(self):
        self.tick(0)
        for i in range(1,7):self.tick(i,False,False)
        self.assertTrue(self.bus.controller.stale_stopped)
        self.tick(7,colour=240)
        self.tick(8)
        self.assertTrue(self.bus.controller.stale_stopped)
        self.tick(9,False)
        self.tick(10)
        self.assertFalse(self.bus.controller.stale_stopped)
        self.assertEqual(self.tracker.stats['reacquired'],1)

    def test_fresh_scan_only(self):
        self.tick(0)
        self.tick(1)
        nf=self.bus.nf
        self.tracker.scan()
        self.bus.t+=.1
        self.tracker.scan()
        self.assertEqual(nf,self.bus.nf)

if __name__=='__main__':unittest.main()


"""Offline R5 tests with frozen camera data and in-memory messages."""
from unittest import TestCase
from unittest.mock import patch
from recovery_probe import trial
from recovery import speed_cap, attach
import gzip,json
from pathlib import Path

class Recovery(TestCase):
    def setUp(self):
        self.t=trial(64,'loss')
        self.track=attach(self.t)
        self.n=self.t.bus.sync
        self.gate=self.n.gate
        self.gate.locked=True
        self.gate.hists=[[1.]]
        self.gate.colour_cost=lambda a,b:0.
        self.n.last_camera_fix=0.
        self.track.history.append((5.,0.,1.3))
        self.sent=[]
        self.n.publish_synced=lambda *args:self.sent.append(args)
    def step(self,t,angles=(),scan=((0.,1.3),)):
        self.t.bus.t=t
        self.n.scan_time=t
        self.track.pending=[(t,a,230,(120,120),[1.]) for a in angles]
        with patch('recovery.groups',return_value=scan):
            self.track.scan()
    def test_two_consistent_frames(self):
        self.step(5.1,[0.])
        self.step(5.2)
        self.assertFalse(self.sent)
        self.step(5.3,[0.])
        self.assertEqual(len(self.sent),1)
        self.assertEqual(self.track.stats['confirmed_after_timeout'],1)
        self.assertEqual(self.n.last_camera_fix,5.3)
    def test_camera_absent_and_timeout(self):
        for i in range(51,67):self.step(i/10)
        self.assertFalse(self.sent)
        self.assertFalse(self.gate.locked)
    def test_ambiguous_scan(self):
        self.step(5.1,[0.])
        self.step(5.2,[],[(0.,1.3),(.1,1.4)])
        self.step(5.3,[0.])
        self.step(5.4,[0.])
        self.assertFalse(self.sent)
    def test_wrong_colour(self):
        self.gate.colour_cost=lambda a,b:1e6
        self.step(5.1,[0.])
        self.step(5.3,[0.])
        self.assertFalse(self.sent)
    def test_duplicate_and_unmatched(self):
        for i,boxes in enumerate(([0.],[0.],[0.,.3],[.8],[.8]),51):
            self.step(5.1 if i==52 else i/10,boxes)
        self.assertFalse(self.sent)
    def test_scan_discontinuity(self):
        self.step(5.1,[0.])
        self.step(5.2,[],[])
        self.step(5.3,[0.],[(0.,2.3)])
        self.step(5.4,[0.])
        self.assertFalse(self.sent)
        self.assertFalse(self.gate.locked)
    def test_replay_original_timeout_until_recovery(self):
        # Isolate the tracking change. Stop at first control divergence.
        from adaptive import install
        from steering import Steering
        t=trial(64,'loss')
        install(t.bus)
        track=attach(t)
        Steering(t.bus)
        ref=json.loads(gzip.decompress((Path(__file__).parent/'steer100'/'064.json.gz').read_bytes()))
        for _,boxes,centers in ref['detections']['loss'][:79]:
            t.advance((boxes,centers))
        self.assertEqual(t.frames[:304],ref['frames']['loss'][:304])
        self.assertTrue(all(not f[32] for f in t.frames[304:314]))
        self.assertEqual(track.stats['confirmed_after_timeout'],1)
        self.assertTrue(t.frames[314][32])
        self.assertAlmostEqual(t.frames[314][0],15.7)
        self.assertLess(abs(t.frames[314][23]-t.frames[314][13]),.2)

class TurnSpeed(TestCase):
    def test_cap_and_sign(self):
        for sign in (-1,1):
            for edge in (True,False):
                self.assertAlmostEqual(speed_cap(.85,.53,.5*sign,-.9*sign,.9*sign,1.6,edge),.65)
                self.assertAlmostEqual(speed_cap(.85,.53,.5*sign,.9*sign,-.9*sign,1.6,edge),.51)
                self.assertAlmostEqual(speed_cap(.55,.53,.5*sign,-.9*sign,.9*sign,1.6,edge),.55)
    def test_unchanged_unsaturated_or_reverse(self):
        for v in (-.2,0,.3,.53):
            self.assertEqual(speed_cap(v,v,.6,-.6,.6,1.6,True),v)
    def test_distance_required(self):
        self.assertAlmostEqual(speed_cap(.85,.53,.5,-.8,.8,1.2,False),.53)

"""Offline tests for J, including the actual search callback."""
import unittest
from collections import Counter
from types import SimpleNamespace as NS
import numpy as np
from identity_d import Memory
from identity_j import Continuity, evidence
from planner_j import weights, recovery_speed, optimize

class ReturnTests(unittest.TestCase):
    def setUp(self):
        t=Continuity.__new__(Continuity)
        t.mem=Memory()
        t.mem.path.append((.9,1.5+0j))
        t.mem.begin(1.,.6+0j)
        t.logs=[];t.verifications=[];t.pending=[];t.static={};t.stats=Counter()
        t.target=1;t.last_cam=.8;t.node=NS(scan_points=[],lidar_max=2.)
        t.tracks={1:NS(key=1,p=1.5+0j,last=1.2,w=.3,path=[(1.2,1.5+0j)])}
        self.t=t
        self.hit=(1.2,5,.65,12,0.,170)
        t.vision=[self.hit]
    def step(self,now):
        self.t.tracks[1].last=now
        self.t.match(now)
    def test_verify(self):
        self.step(1.2)
        self.assertIsNotNone(self.t.mem.start)
        self.step(1.3)
        self.assertIsNone(self.t.mem.start)
        self.assertEqual(self.t.verified_at,1.3)
        self.assertEqual(self.t.verifications,[[1.3,1,1.,[1.2],2]])
    def test_missing(self):
        self.t.vision=[]
        for now in (1.2,1.3,1.4,10.2,10.3):self.step(now)
        self.assertEqual(self.t.mem.start,1.)
        self.assertFalse(self.t.verifications)
    def test_duplicate(self):
        self.t.last_cam=-10.
        self.t.vision=[self.hit]*2
        self.step(1.2);self.step(1.3)
        self.assertEqual(self.t.mem.start,1.)
    def test_stale(self):
        self.assertFalse(evidence([self.hit],self.t.tracks[1].path,1.3,1.25))
        self.assertFalse(evidence([self.hit],self.t.tracks[1].path,2.3,1.))
    def test_mismatches(self):
        for i,val in [(1,None),(2,.26),(3,90),(4,-.4),(5,60)]:
            row=list(self.hit);row[i]=val
            self.assertFalse(evidence([row],self.t.tracks[1].path,1.3,1.))
    def test_interrupted_scans(self):
        self.step(1.2);self.step(1.4)
        self.assertFalse(self.t.verifications)

class WeightTests(unittest.TestCase):
    def test_deficit(self):
        self.assertGreater(weights(2.,.9,None,0.,True)[0],weights(1.2,.9,None,0.,True)[0])
        self.assertGreater(weights(2.,.9,None,0.,True)[0],weights(2.,.9,None,0.,False)[0])
    def test_risk(self):
        a=weights(1.4,.9,None,0.,False)
        b=weights(1.4,.5,.7+.1j,.8,False)
        self.assertGreater(b[1],a[1])
        self.assertGreater(b[2],a[2])
    def test_excluded(self):
        a,n=optimize([(.6,0),(.3,.2)],np.array([-.01,.03]),(.6,0),0.,.3,.3,
            np.full(16,2.+0j),None,.8,weights(2.,1.,None,0.,True))
        self.assertEqual(n,6)
        self.assertTrue(np.isinf(a[0]) and np.isfinite(a[1]))

class RecoveryTests(unittest.TestCase):
    def speed(self,dist=1.9,v=.35,elapsed=1.,conf=.9,angle=.1,turn=.3):
        return recovery_speed(v,dist,.50,turn,angle,conf,.28,.2,1.,.85,elapsed)
    def test_stopped_and_near(self):
        self.assertEqual(self.speed(v=0),0.)
        self.assertEqual(self.speed(dist=1.24),.35)
    def test_limits(self):
        for params in [dict(elapsed=-1.),dict(elapsed=8.),dict(angle=.7),dict(conf=.4)]:
            self.assertEqual(self.speed(**params),.35)
    def test_speed_envelope(self):
        self.assertGreater(self.speed(),self.speed(elapsed=.1))
        self.assertGreater(self.speed(),self.speed(elapsed=6.9))
        self.assertLessEqual(self.speed(turn=.7),.85-.211*.7)


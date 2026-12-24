"""Offline feature separation and reference checks for N pairs."""
import unittest
from types import SimpleNamespace as Obj
import n_pairs as lab
from n_pairs_plan import Pair
from l_variants import BaselineScore

class TestNPairs(unittest.TestCase):
    def controller(self,key):
        t=Obj(ctrl=None,integrate=None,match=None,target=12,tracks={},static={})
        return t,Pair(t,Obj(original=None),key)

    def test_two_additions(self):
        self.assertEqual(lab.ALL,('P','AG','AC','GC','A','G','C','N'))
        for bad in ('','A','G','C','AGC','N','P'):
            with self.assertRaises(ValueError):self.controller(bad)

    def test_identity_unchanged(self):
        for key in lab.ARMS:
            t,plan=self.controller(key)
            self.assertEqual(plan.arm,'P')
            self.assertIsInstance(t.mem,BaselineScore)

    def test_long_range_only_in_A(self):
        for key in lab.ARMS:
            t,plan=self.controller(key)
            t.tracks[11]=Obj(last=5,v=.06,w=.35,p=2.8+.4j)
            t.static[11]=8
            self.assertEqual(plan.choose(5.,0.) is not None,'A' in key)

    def test_same_seeds_as_matched_N(self):
        plan=lab.protocol()['plan']
        self.assertEqual(len(set(z['seed'] for z in plan)),100)
        self.assertEqual(plan,lab.c.plan())
        self.assertEqual(plan,[z['condition'] for z in lab.ref.ref])

    def test_first_round_activations(self):
        pack=lab.read(lab.OUT,1)
        for a in lab.ARMS:
            z=pack['records'][a]['summary']['scores']['tree']
            counts=z['plan_counts']
            self.assertGreater(counts['path_memory'],0)
            for code,k in zip('AGC',['preview_ticks','pre_boost','curve_ticks']):
                self.assertEqual(counts.get(k,0)>0,code in a)
            self.assertEqual(z['enabled'],a)

if __name__=='__main__':
    unittest.main()



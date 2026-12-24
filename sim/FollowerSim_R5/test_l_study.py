"""Checks for feature independence in the matched L study."""
import unittest
from types import SimpleNamespace
import numpy as np
import planner_l as full
import l_variants as lab
from identity_l import Memory,Original

class TestLStudy(unittest.TestCase):
    def test_factorial(self):
        self.assertEqual(set(lab.ARMS),{'V','P','R','PR','VR','VP'})
        for key in 'VPR':
            self.assertEqual(sum(key in name for name in lab.ARMS),3)

    def test_association(self):
        a=lab.BaselineScore()
        b=Original()
        for m in (a,b):
            m.path.extend((i*.1,1+i*.07+.1j) for i in range(20))
            m.begin(2.,1.5)
        for now in (2.1,2.9,3.8,5.):
            self.assertEqual(a.predicted(now),b.predicted(now))
            for z in (1.55,3.03,3.1+.1j,3.25+.4j):
                self.assertEqual(a.score(z,now),b.score(z,now))

    def test_timeout_keeps_ablation(self):
        for k in lab.ARMS:
            t=SimpleNamespace(ctrl=None,integrate=None,mem=Memory())
            def reset(now):t.mem=Original()
            t.match=reset
            plan=lab.TrialPlan(t,SimpleNamespace(original=None),k)
            self.assertEqual(plan.arm,k)
            self.assertEqual(isinstance(t.mem,lab.BaselineScore),'R' not in k)
            if 'R' not in k:
                t.match(12)
                self.assertIsInstance(t.mem,lab.BaselineScore)

    def setUp(self):
        self.args=([.5,.5,.4],[.65,-.65,0],.4,.4,1.65+.65j,.3+0j,1+.14j)

    def test_full_matches_reference(self):
        for point in (None,.91+.2j):
            np.testing.assert_array_equal(full.outlook(*self.args,point),
                                          lab.outlook(*self.args,point,True))

    def test_no_extra_cost_without_planner_features(self):
        a,b=lab.outlook(*self.args,None,False)
        np.testing.assert_array_equal(a,[0,0,0])
        np.testing.assert_array_equal(b,[0,0,0])

    def test_path_only(self):
        a,b=lab.outlook(*self.args,.9+.22j,False)
        self.assertFalse(a.any())
        self.assertLess(b[0],b[1])
        changed=(*self.args[:4],1.0-.7j,.05j,None)
        np.testing.assert_array_equal(b,lab.outlook(*changed,.9+.22j,False)[1])

    def test_visibility_only(self):
        a,b=lab.outlook(*self.args,None,True)
        self.assertGreater(a[1],.6)
        self.assertLess(a[0],.6)
        self.assertLess(b[0],b[1])


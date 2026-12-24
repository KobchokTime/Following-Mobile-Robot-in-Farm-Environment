import unittest
import identity_d as d

class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.m=m=d.Memory()
        for j in range(20):
            m.path.append((j/10,.5+j*.05+max(j-14,0)*.05j))
        m.begin(2.,1+.4j)
    def test_reachable_and_far_side(self):
        self.assertIsNotNone(self.m.score(1.57+.58j,2.5))
        self.assertIsNone(self.m.score(1.2-.6j,3))
        self.assertIsNone(self.m.score(1+.39j,2.5))
        self.assertIsNone(self.m.score(3+.6j,2.2))
        self.assertIsNone(self.m.score(4+.6j,12.1))
    def test_ego_rotation(self):
        m=self.m;p=m.predicted(3.2)
        m.shift(-1j,.05)
        for a,b in zip(p,m.predicted(3.2)):
            self.assertAlmostEqual((a+.226-.05)*(-1j)-.226,b)
    def test_time_and_identity(self):
        m=self.m
        self.assertFalse(m.confirm(2,2))
        self.assertFalse(m.confirm(2.1,4))
        self.assertFalse(m.confirm(2.3,4))
        self.assertTrue(m.confirm(2.4,4))
    def test_two_motion_hypotheses_diverge(self):
        coast,bend,resume=self.m.predicted(3.4)
        self.assertGreater(coast.imag,bend.imag)
        self.assertGreater(bend.imag,resume.imag)

if __name__=='__main__':unittest.main()

"""Freeze unmodified R except three gates. Verify all gates with the same sensor fixture."""
import inspect,unittest
from types import SimpleNamespace as NS
import test_planner_r as base
import r_variants as variants
import planner_r as ref

class TestArms(unittest.TestCase):
    def test_exact_command(self):
        code=inspect.getsource(variants.Variant.command)
        for key in variants.ARMS:
            gate=f"self.omit!='{key}' and "
            self.assertEqual(code.count(gate),1)
            code=code.replace(gate,'')
        self.assertEqual(code.strip(),inspect.getsource(ref.LocalPlan.command).strip())

    def planner(self,arm):
        old=base.TestR().plan()
        t=old.tracker
        t.integrate=lambda now:None
        t.match=lambda now:None
        plan=variants.Variant(t,NS(original=lambda *a:(.46,.12)),arm)
        plan.key=1;plan.fix=.9;plan.streak=3;plan.display={}
        plan.last=1.;plan.last_call=.9;plan.side=1
        t.mem.path.extend([(.6,1.63+0j),(.8,1.75+0j),(1.,1.87+0j)])
        t.static={2:9}
        t.tracks[2]=NS(key=2,last=1.,p=2.82+.46j,w=.34,v=.08j)
        return plan

    def test_lock(self):
        for a in variants.ARMS:
            p=self.planner(a)
            self.assertEqual(p.choose(1.,0.) is None,a=='E')
    def test_gates(self):
        for a in variants.ARMS:
            p=self.planner(a)
            p.choose=lambda now,bearing:complex(3.,.46)
            p.command(.55,.1,(2.,0.),0.,False)
            for k,feature in variants.FEATURES.items():
                self.assertEqual(p.extra[10][feature],a!=k)
            if a=='I':self.assertNotIn('intercept',p.extra[10])
            if a=='S':self.assertIsNone(p.profile_v)
    def test_invalid(self):
        with self.assertRaises(ValueError):self.planner('X')
if __name__=='__main__':unittest.main()

"""L simulation. Keep confirmed history across short gaps, never publish predictions."""
from collections import deque
from identity_d import Continuity as D, Memory as Original, Observation, unit
from math import exp

class Memory(Original):
    def __init__(self):
        super().__init__()
        self.trail=deque(maxlen=48)

    def shift(self,z,dx):
        super().shift(z,dx)
        self.trail=deque(((s,(p-dx)*z) for s,p in self.trail),maxlen=48)

    def forecast(self,now):
        dt=min(4.,max(0.,now-self.path[-1][0]))
        # Smoothly return to the historical heading after the lateral manoeuvre.
        heading=self.long if abs(self.long)>.18 else self.v
        return self.anchor+heading*dt+(self.v-heading)*(.72*(1-exp(-dt/.72)))

    def predicted(self,now):
        return (self.forecast(now),*super().predicted(now))

    def score(self,p,now):
        err=super().score(p,now)
        if err is None:return None
        return .72*err+.28*min(1.6,abs(p-self.forecast(now)))

class Continuity(D):
    def __init__(self,bus):
        super().__init__(bus)
        self.mem=Memory()

    def match(self,now):
        super().match(now)
        if not isinstance(self.mem,Memory):self.mem=Memory()

    def scan(self):
        super().scan()
        now=self.node.now_sec()
        mem=self.mem
        while mem.trail and now-mem.trail[0][0]>4.8:mem.trail.popleft()
        if self.last_pub==now and mem.path and mem.start is None:
            mem.trail.append((now,mem.path[-1][1]+.226))
        if hasattr(self,'planner'):
            h=self.planner.display
            def xy(p):return [round(float(p.real),3),round(float(p.imag),3)]
            if mem.trail:h['trail']=[xy(p) for t,p in list(mem.trail)[::-3][::-1]]
            if mem.start is not None:
                self.stats['occlusion_forecast']+=1
                h.update(mode='SEARCH',goal=xy(mem.forecast(now)+.226),obstacle=xy(mem.screen+.226))

def attach(trial):
    c=Continuity(trial.bus)
    advance=trial.advance
    def delayed(detection):
        boxes,pts=detection
        assert len(c.features)==len(pts)
        tagged=[]
        for row,feat in zip(pts,c.features):
            v=Observation(row);v.feature=feat;tagged.append(v)
        advance((boxes,tagged))
    trial.advance=delayed
    return c




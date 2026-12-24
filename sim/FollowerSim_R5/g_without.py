"""Single deletions from archived G. Identical sensor access and stale-stop behavior."""
import math
import numpy as np
from planner_g import LocalPlan as G, quality, clip, sweep, tangent, chase_speed, braking, close_gap, detour
from planner_f import LocalPlan as F

ARMS=('confidence_off','terrain_off','memory_off')

class Deletion(G):
    def __init__(self,tracker,steer,arm):
        if arm not in ARMS:raise ValueError(arm)
        self.arm=arm
        super().__init__(tracker,steer)

    def update(self,now,before,cur,dx):
        super().update(now,before,cur,dx)
        if self.arm=='terrain_off':self.risk=0.

    def choose(self,now,angle):
        if self.arm=='memory_off':return F.choose(self,now,angle)
        return super().choose(now,angle)

    def command(self,v,w,xy,angle,at_edge):
        t=self.tracker;n=self.ctrl;now=self.last
        p=self.choose(now,angle)
        if p is not None:
            self.until=now+.65
            self.detour_until=now+6.
        tr=t.tracks.get(t.target)
        if t.last_pub>=0 and now-t.last_pub>.35:self.recovery=now+5.
        orig=v
        dist=math.hypot(*xy)
        recovered=now<=self.recovery
        active=now<=self.until
        near=now<=self.detour_until
        fresh=tr and tr.last==now and not at_edge
        continuous=self.key==t.target and now-self.fix<.16
        self.streak=(self.streak+1 if continuous else 1) if fresh else 0
        self.fix=now
        self.key=t.target
        conf=quality(now-t.last_cam,self.streak,tr.w,angle,n.bearing_rate) if fresh else 0.
        # Restore F's basic eligibility for acceleration. No confidence scaling.
        if self.arm=='confidence_off':
            conf=float(bool(fresh and now-t.last_cam<.65 and abs(angle)<(.71 if near else .49)))
        if recovered or near:
            if conf>=.55:
                self.stats['confirmed']+=1
                speed=max(n.v_wheels,(self.l+self.r)*.5)
                if near:
                    fast=close_gap(v,dist,abs(tr.v),0 if active else w,speed,
                                   n.latency_s+.08*self.risk,n.max_decel,n.max_linear_speed)
                else:fast=chase_speed(v,dist,abs(tr.v),w,n.v_wheels,n.latency_s,n.max_decel,n.max_linear_speed)
                v+=conf*(fast-v)
            else:self.stats['limited_conf']+=1
        boosted=v>orig+1e-6
        if boosted:self.stats['catch_request']+=1
        if not active:
            actual=self.passthrough(v,w,xy,angle,at_edge=at_edge)
            if boosted:self.record(now,'catch',orig,actual,5.)
            return actual
        if p is not None:
            self.stats['plan']+=1
            guard=tangent(p,self.side,.60+.23*clip((p.real-1.)/.75,0.,1.))
            if p.real<.30:guard=0.
            if p.real>-.39:
                desired=clip(1.85*guard,-.55,.55)
                if abs(angle)>.38 and self.side*angle>0:desired=self.side*max(0.,self.side*desired)
                if self.side*w>self.side*desired:w=desired
                # Limit inward yaw while the axle approaches the obstacle.
                if p.real<1.25 and recovered and self.side*w>0:
                    w=self.side*min(self.side*w,.12)
        if p is None or abs(p)<1.12:
            if self.arm!='confidence_off' and conf<.55:v=min(v,.59)
            if self.memory_only:
                self.stats['memory_commands']+=1
                v=min(v,.57)
            v=detour(v,dist,w,n.max_linear_speed)
            if v>.59:self.stats['pace_ticks']+=1
        scan=[(x,y) for x,y in n.scan_xy if -.99<x<1.7 and abs(y)<1.3]
        if p is not None and self.memory_only:
            # A conservative virtual scan of the remembered surface for clearance only.
            for a in np.linspace(0,2*math.pi,32,endpoint=False):
                scan.append((p.real-.226+.21*math.cos(a),p.imag+.21*math.sin(a)))
        # De-rate braking and extend reaction time when the scan disagrees
        # with the drive estimate. Keep reserve for continued drift after zero.
        margin=.083 if self.arm=='terrain_off' else .09+.032*self.risk
        decel=n.max_decel if self.arm=='terrain_off' else n.max_decel*(.93-.28*self.risk)
        self.stats['terrain_ticks']+=int(self.risk>.25)
        vs=[];ws=[]
        for speed in (v,.78*v,.5*v,0.):
            for turn in (w,0.,-.10,.10,-.22,.22,-.45,.45,-.72,.72):
                vs.append(speed);ws.append(clip(turn,-n.angular_limit,n.angular_limit))
        def gaps(vs,ws):
            arc=sweep(scan,vs,ws,n.v_wheels,n.last_angular)
            stop=braking(scan,vs,ws,self.l,self.r,n.latency_s+.12*self.risk,decel)
            self.stats['brake_reject']+=int(np.sum((arc>=margin)&(stop<margin)))
            return np.minimum(arc,stop)
        clearance=gaps(vs,ws)
        options=[]
        for j,(u,b,gap) in enumerate(zip(vs,ws,clearance)):
            if gap<margin:continue
            cost=2.2*abs(v-u)+abs(b-w)+.18*abs(b-n.last_angular)+4.5*max(0,.16+.03*self.risk-gap)
            options.append((cost,j))
        if not options:
            self.stats['hold']+=1
            return self.record(now,'hold',orig,(0.,0.),float(max(clearance)))
        j=min(options)[1]
        if j:self.stats['reroute']+=1
        u=n.obstacle_limited(vs[j],None,ws[j])
        u,b=n.stopped_turn(u,ws[j],None)
        gap=float(clearance[j])
        if (u,b)!=(vs[j],ws[j]):
            gap=float(gaps([u],[b])[0])
            if gap<margin:
                self.stats['hold']+=1
                return self.record(now,'hold',orig,(0.,0.),gap)
        return self.record(now,'bypass',orig,(u,b),gap)






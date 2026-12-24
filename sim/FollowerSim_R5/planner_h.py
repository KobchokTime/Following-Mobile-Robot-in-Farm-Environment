"""Simulation H. Keep G identity, speed gating and obstacle memory unchanged."""
import math
import numpy as np
from planner_g import LocalPlan as G, quality, tangent, clip, close_gap, chase_speed, detour
from planner_f import wheels

def margin(speed,turn,closing,risk):
    # Only add the motion reserve for motion toward a return. A parallel
    # pass keeps the nominal clearance plus an allowance for corner swing.
    return .083+.014*np.abs(turn)+np.minimum(.055,
        (.032+.022*risk)*np.maximum(0.,closing)+.006*np.abs(speed)*risk)

def predict(scan,vs,ws,left,right,delay,decel,risk):
    """Predict the rectangular footprint during cruise and a delayed stop.
    Advance two branches per command, both with differential wheel saturation."""
    vs=np.asarray(vs,float);ws=np.asarray(ws,float)
    if not scan:return np.full_like(vs,5.),np.full_like(vs,4.9)
    pts=np.asarray(scan,float);px=pts[:,0]+.226;py=pts[:,1]
    m=len(vs)
    x=np.zeros(2*m);y=x.copy();yaw=x.copy()
    l=x+left;r=x+right;low=x+5.;slack=x+5.
    v=np.tile(vs,2);w=np.tile(ws,2)
    dt=.05
    reaction=math.ceil((delay+.10+.04*risk)/dt)
    stop_rate=decel*(1.-.12*risk)
    steps=max(22,reaction+math.ceil(.85/(dt*stop_rate)))
    last=None
    for j in range(steps+1):
        ca=np.cos(yaw);sa=np.sin(yaw)
        dx=px-x[:,None];dy=py-y[:,None]
        rx=np.abs(dx*ca[:,None]+dy*sa[:,None])-.25
        ry=np.abs(dy*ca[:,None]-dx*sa[:,None])-.24
        gap=np.maximum(rx,ry).min(axis=1)
        low=np.minimum(low,gap)
        speed=(l+r)*.5;omega=(r-l)/.422
        closing=0. if last is None else (last-gap)/dt
        slack=np.minimum(slack,gap-margin(speed,omega,closing,risk))
        last=gap
        if j==reaction:
            v[m:]=0;w[m:]=0
        if j==steps:break
        ramp=dt if j<reaction else np.where(np.arange(2*m)<m,dt,dt*stop_rate)
        nl,nr=wheels(l,r,v,w,ramp)
        angle=dt*(omega+(nr-nl)/.422)*.5
        travel=dt*(speed+.5*(nl+nr))*.5
        x+=travel*np.cos(yaw+.5*angle);y+=travel*np.sin(yaw+.5*angle)
        yaw+=angle;l,r=nl,nr
        if j+1==22:
            # The cruise path has a fixed 1.1 s horizon. Only extend the
            # braking path until both wheels reach rest.
            v[:m]=0.;w[:m]=0.;l[:m]=0.;r[:m]=0.
    return np.minimum(low[:m],low[m:]),np.minimum(slack[:m],slack[m:])

class Release:
    """Immediate stop, then require two consecutive clear scans to restart."""
    def __init__(self):
        self.reset()
    def reset(self):
        self.held=False;self.count=0;self.last=None
    def block(self):
        self.held=True;self.count=0;self.last=None
    def allow(self,now,extra):
        if extra<0:
            self.block()
            return False
        if not self.held:return True
        if extra<.010:
            self.block()
            return False
        self.count=self.count+1 if self.last is not None and .06<=now-self.last<=.14 else 1
        self.last=now
        if self.count<2:return False
        self.reset()
        return True

class LocalPlan(G):
    def __init__(self,tracker,steer):
        super().__init__(tracker,steer)
        self.release=Release()
        self.decisions=[]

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
            self.release.reset()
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
            if conf<.55:v=min(v,.59)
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
        self.stats['terrain_ticks']+=int(self.risk>.25)
        speeds=(v,.78*v,.50*v,.25*v,0.)
        turns=(w,0.,-.10,.10,-.22,.22,-.45,.45,-.72,.72)
        options=list(dict.fromkeys((u,clip(b,-n.angular_limit,n.angular_limit)) for u in speeds for b in turns))
        vs,ws=zip(*options)
        def paths(vs,ws):
            return predict(scan,vs,ws,self.l,self.r,n.latency_s,n.max_decel,self.risk)
        gaps,slack=paths(vs,ws)
        self.stats['predictions']+=len(options)
        self.stats['margin_reject']+=int(np.sum((gaps>=.083)&(slack<0)))
        def cost(j):
            u,b=options[j]
            # Penalise approaching the inflated footprint and prolonged
            # stationary selection when the target is already too far away.
            stall=.42 if abs(u)<.015 and v>.1 and dist>1.5 else 0.
            return (2.2*abs(v-u)+abs(b-w)+.18*abs(b-n.last_angular)
                    +4.3*max(0.,.068-slack[j])+stall)
        def hold(reason):
            self.stats[reason]+=1
            self.stats['hold']+=1
            self.decisions.append([round(now,2),reason,round(float(max(slack)),6)])
            return self.record(now,'hold',orig,(0.,0.),float(max(gaps)))
        # A zero from the corridor limiter may be specific to a single arc.
        # Check alternatives without overriding any rate or scan-age limit.
        order=sorted((j for j,h in enumerate(slack) if h>=0.),key=cost)
        if self.release.held:order.sort(key=lambda j:slack[j]<.010)
        best=None
        for j in order:
            u,b=options[j]
            if abs(u)<.015 and (abs(w)<.03 or b*w<=0 or abs(b)>abs(w)+1e-6):continue
            if abs(u)<.015 and abs(b)<.03:continue
            u=n.obstacle_limited(u,None,b)
            u,b=n.stopped_turn(u,b,None)
            if abs(u)<.015 and (abs(w)<.03 or b*w<=0 or abs(b)>abs(w)+1e-6):continue
            if abs(u)<.015 and abs(b)<.03:continue
            gap=float(gaps[j]);extra=float(slack[j])
            if (u,b)!=options[j]:
                check,spare=paths([u],[b]);gap=float(check[0]);extra=float(spare[0])
                if extra<0.:continue
            if self.release.held and extra<.010:continue
            best=(j,u,b,gap,extra)
            break
        if best is None:
            self.release.block()
            return hold('blocked')
        j,u,b,gap,extra=best
        held=self.release.held
        if not self.release.allow(now,extra):return hold('confirm')
        if held:self.stats['releases']+=1
        if j:self.stats['reroute']+=1
        self.decisions.append([round(now,2),'release' if held else 'go',round(extra,6)])
        return self.record(now,'bypass',orig,(u,b),gap)


"""Simulation F. Only consume the E track, scan, wheel feedback and command history."""
import math
import numpy as np
from planner_e import LocalPlan as PlanE, tangent, clip, sweep, chase_speed

def close_gap(v,dist,pace,turn,speed,delay,decel,limit):
    # Saturate early on an open straight, release the boost as the gap closes.
    if v<=0 or decel<=0 or dist<=1.33:return v
    debt=dist-1.2
    stop=math.sqrt(2*decel*max(0.,debt-max(0.,speed)*delay))
    demand=clip(pace,0.,limit)+1.55*debt
    return max(v,min(limit-.17*abs(turn),demand,stop))

def detour(v,dist,turn,limit):
    # Make room for differential steering at wheel saturation. Replace the
    # blanket 0.59 m/s limit with a gap-dependent envelope.
    if v<=0:return v
    return min(v,limit-.211*abs(turn),.59+.26*clip((dist-1.30)/.38,0.,1.))

def wheels(left,right,v,w,dt):
    def ramp(x,u):return x+np.clip(np.clip(u,-.85,.85)-x,-dt,dt)
    return ramp(left,v-.211*w),ramp(right,v+.211*w)

def braking(scan,vs,ws,left,right,delay,decel):
    """One more command over the reaction interval, then decelerate both wheels.
    Use the wheel ramp of the simulated drive. Include spin from unequal ramps."""
    vs=np.asarray(vs,float);ws=np.asarray(ws,float)
    if not scan:return np.full(len(vs),5.)
    points=np.asarray(scan,float)
    px=points[:,0]+.226;py=points[:,1]
    x=np.zeros(len(vs));y=x.copy();yaw=x.copy()
    l=x+left;r=x+right;low=x+5.
    dt=.05
    reaction=math.ceil((delay+.10)/dt)
    for j in range(reaction+math.ceil(.85/(dt*decel))+1):
        if j<reaction:l,r=wheels(l,r,vs,ws,dt)
        else:l,r=wheels(l,r,0.,0.,dt*decel)
        yaw+=dt*(r-l)/.422
        a=np.cos(yaw);b=np.sin(yaw)
        x+=dt*.5*(l+r)*a;y+=dt*.5*(l+r)*b
        dx=px-x[:,None];dy=py-y[:,None]
        rx=np.abs(dx*a[:,None]+dy*b[:,None])-.25
        ry=np.abs(dy*a[:,None]-dx*b[:,None])-.24
        low=np.minimum(low,np.maximum(rx,ry).min(axis=1))
        if j>=reaction and not (l.any() or r.any()):break
    return low

class LocalPlan(PlanE):
    def __init__(self,tracker,steer):
        super().__init__(tracker,steer)
        self.last=None
        self.l=self.r=self.v=self.w=0.
        self.detour_until=-10.
    def plan(self,v,w,xy,angle,at_edge=False):
        now=self.tracker.node.now_sec()
        dt=0. if self.last is None else max(0.,now-self.last)
        # A pause in measurements is subject to the controller's stale stop.
        self.l,self.r=wheels(self.l,self.r,self.v,self.w,min(.35,dt))
        if dt>.35:self.l,self.r=wheels(self.l,self.r,0.,0.,dt-.35)
        self.last=now
        self.v,self.w=self.command(v,w,xy,angle,at_edge)
        return self.v,self.w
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
        fresh=tr and tr.last==now and not at_edge and now-t.last_cam<.65
        if fresh and (recovered or near) and abs(angle)<(.71 if near else .49):
            if near:
                # Use actual planned curvature below for the wheel reserve.
                speed=max(n.v_wheels,(self.l+self.r)*.5)
                v=close_gap(v,dist,abs(tr.v),0 if active else w,speed,n.latency_s,n.max_decel,n.max_linear_speed)
            else:
                v=chase_speed(v,dist,abs(tr.v),w,n.v_wheels,n.latency_s,n.max_decel,n.max_linear_speed)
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
            v=detour(v,dist,w,n.max_linear_speed)
            if v>.59:self.stats['pace_ticks']+=1
        scan=[(x,y) for x,y in n.scan_xy if -.99<x<1.7 and abs(y)<1.3]
        vs=[];ws=[]
        for speed in (v,.78*v,.5*v,0.):
            for turn in (w,0.,-.10,.10,-.22,.22,-.45,.45,-.72,.72):
                vs.append(speed);ws.append(clip(turn,-n.angular_limit,n.angular_limit))
        def gaps(vs,ws):
            arc=sweep(scan,vs,ws,n.v_wheels,n.last_angular)
            stop=braking(scan,vs,ws,self.l,self.r,n.latency_s,n.max_decel)
            self.stats['brake_reject']+=int(np.sum((arc>=.083)&(stop<.083)))
            return np.minimum(arc,stop)
        clearance=gaps(vs,ws)
        options=[]
        for j,(u,b,gap) in enumerate(zip(vs,ws,clearance)):
            if gap<.083:continue
            cost=2.2*abs(v-u)+abs(b-w)+.18*abs(b-n.last_angular)+4.*max(0,.155-gap)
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
            if gap<.083:
                self.stats['hold']+=1
                return self.record(now,'hold',orig,(0.,0.),gap)
        return self.record(now,'bypass',orig,(u,b),gap)


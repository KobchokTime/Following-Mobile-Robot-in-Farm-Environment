"""E: simulation-only local path planner using D's observations and a scan footprint."""
import math
from collections import Counter
import numpy as np

def clip(x,a,b):return max(a,min(b,x))

def chase_speed(v,dist,pace,turn,current,latency,decel,limit):
    """Close a measured range deficit but retain stopping room for a stationary target."""
    room=dist-1.20
    if v<=0 or room<=.14 or decel<=0:return v
    brake=math.sqrt(2*decel*max(0.,room-max(0.,current)*latency))
    desired=clip(pace,0.,limit)+.9*room
    return max(v,min(limit,desired,brake,limit-.26*min(1.,abs(turn))))

def tangent(p,side,clearance=.73):
    # Angle of the near tangent to a disk inflated for the chassis and margin.
    if p.real<=0:return 0.
    return math.atan2(p.imag,p.real)-side*math.asin(min(1.,clearance/abs(p)))

def sweep(scan,v,w,current,omega):
    """Minimum signed clearance along each arc, in the chassis frame, metres."""
    v=np.asarray(v,float);w=np.asarray(w,float)
    if len(scan)==0:return np.full(len(w),5.)
    pts=np.asarray(scan,float)
    px=pts[:,0]+.226;py=pts[:,1]
    x=np.zeros(len(w));y=x.copy();yaw=x.copy()
    u=x+current;turn=x+omega
    low=x+5.
    for j in range(12):
        a=np.cos(yaw);b=np.sin(yaw)
        dx=px-x[:,None];dy=py-y[:,None]
        rx=np.abs(dx*a[:,None]+dy*b[:,None])-.25
        ry=np.abs(dy*a[:,None]-dx*b[:,None])-.24
        # Conservative L-infinity separation includes both rear corners.
        low=np.minimum(low,np.maximum(rx,ry).min(axis=1))
        u+=np.clip(v-u,-.10,.10)
        turn+=np.clip(w-turn,-.43,.43)
        yaw+=turn*.1
        x+=u*.1*np.cos(yaw);y+=u*.1*np.sin(yaw)
    return low

class LocalPlan:
    def __init__(self,tracker,steer):
        self.tracker=tracker;self.ctrl=tracker.ctrl
        self.passthrough=steer.original
        steer.original=self.plan
        self.obstacle=None;self.side=0;self.until=-10.
        self.stats=Counter();self.log=[]
        self.recovery=-10.
    def choose(self,now,angle):
        t=self.tracker
        old=t.tracks.get(self.obstacle)
        if old and old.key!=t.target and now-old.last<.31 and old.p.real>-.82 and abs(old.p)<2.8:
            return old.p+.226
        self.obstacle=None
        items=[]
        for k,tr in t.tracks.items():
            if tr.last!=now or k==t.target or t.static.get(k,0)<7:continue
            p=tr.p+.226
            lateral=p.imag*math.cos(angle)-p.real*math.sin(angle)
            if .36<p.real<2.55 and abs(lateral)<.84 and .18<tr.w<.53:
                items.append((abs(p),k,p,lateral))
        if not items:return None
        _,self.obstacle,p,dy=min(items)
        self.side=1 if (p.imag if abs(p.imag)>.12 else dy)>0 else -1
        return p
    def plan(self,v,w,xy,angle,at_edge=False):
        t=self.tracker;n=self.ctrl;now=t.node.now_sec()
        p=self.choose(now,angle)
        tr=t.tracks.get(t.target)
        if t.last_pub>=0 and now-t.last_pub>.35:self.recovery=now+5.
        orig=v
        # Only request extra pace on a valid measurement and recent image match.
        if (tr and tr.last==now and not at_edge and now-self.recovery<=0
                and now-t.last_cam<.65 and abs(angle)<.49):
            v=chase_speed(v,math.hypot(*xy),abs(tr.v),w,n.v_wheels,n.latency_s,n.max_decel,n.max_linear_speed)
        boosted=v>orig+1e-6
        if boosted:self.stats['catch_request']+=1
        if p is not None:
            self.until=now+.65
            self.stats['plan']+=1
            # Commit to the bypass side until the rear has cleared. Keep the
            # tangent as a heading constraint, not as an artificial target.
            # Aim wide early and unwind before losing camera coverage. The rear
            # corner is still subject to the full sweep throughout the turn.
            guard=tangent(p,self.side,.60+.23*clip((p.real-1.0)/.75,0.,1.))
            if p.real<.30:guard=0.
            if p.real>-.39:
                desired=clip(1.85*guard,-.55,.55)
                if abs(angle)>.38 and self.side*angle>0:desired=self.side*max(.0,self.side*desired)
                if self.side*w>self.side*desired:w=desired
            if abs(p)<1.12:v=min(v,.59)
        if p is None and now>self.until:
            actual=self.passthrough(v,w,xy,angle,at_edge=at_edge)
            if boosted:self.record(now,'catch',orig,actual,5.)
            return actual
        # Sample turn rates and slower options, including a stationary pivot.
        # No exemptions in the footprint test, including the tracked person.
        scan=[(x,y) for x,y in n.scan_xy if -.99<x<1.7 and abs(y)<1.3]
        vs=[];ws=[]
        for speed in (v,.55*v,0.):
            for turn in (w,0.,-.2,.2,-.45,.45,-.72,.72):
                vs.append(speed);ws.append(clip(turn,-n.angular_limit,n.angular_limit))
        clearance=sweep(scan,vs,ws,n.v_wheels,n.last_angular)
        options=[]
        for j,(u,b,gap) in enumerate(zip(vs,ws,clearance)):
            if gap<.083:continue
            cost=2.2*abs(v-u)+abs(b-w)+.13*abs(b-n.last_angular)+3.5*max(0,.14-gap)
            options.append((cost,j))
        if not options:
            self.stats['hold']+=1
            return self.record(now,'hold',orig,(0.,0.),float(max(clearance)))
        j=min(options)[1]
        if j:self.stats['reroute']+=1
        # Keep original obstacle limiting, scan-age, braking and spin checks.
        # During a committed detour this arc replaces the reactive aim-offset
        # selector. Check against every return, without a target exclusion.
        u=n.obstacle_limited(vs[j],None,ws[j])
        u,b=n.stopped_turn(u,ws[j],None)
        gap=float(clearance[j])
        if (u,b)!=(vs[j],ws[j]):
            gap=float(sweep(scan,[u],[b],n.v_wheels,n.last_angular)[0])
            if gap<.083:
                self.stats['hold']+=1
                return self.record(now,'hold',orig,(0.,0.),gap)
        return self.record(now,'bypass',orig,(u,b),gap)
    def record(self,now,mode,orig,actual,clearance):
        v,w=actual
        self.stats[mode+'_ticks']+=1
        if v>orig+1e-6:self.stats['faster']+=1
        self.log.append([round(now,2),mode,round(orig,5),round(v,5),round(w,5),round(clearance,5)])
        return actual

"""I: sensor-only local trajectory prediction, visibility and sampled MPC.
Uses H's delayed stop checks and release gate unchanged. Simulation only.
"""
import math
import numpy as np
from identity_d import robust_velocity, limit
from planner_g import quality, tangent, clip, close_gap, chase_speed, detour
from planner_f import wheels
from planner_h import LocalPlan as H, predict

def forecast(history,now,point,confidence):
    """Future person centres in the current chassis frame every 100 ms.
    D has already registered the observation history into the latest scan.
    Drop discontinuous samples. Blend a recent velocity with the longer
    heading and damp extrapolation, especially when confidence is weak.
    """
    points=[(now,point)]
    for t,q in reversed(history):
        if t>=now:continue
        dt=points[-1][0]-t
        if dt>.16 or now-t>1.21 or abs(points[-1][1]-q)>.12+1.55*dt:break
        points.append((t,q))
    points.reverse()
    recent=robust_velocity(points)
    long=limit((point-points[0][1])/max(.1,now-points[0][0]),1.35)
    times=np.arange(1,17)*.1
    blend=np.minimum(.48,.10+.26*times)
    weight=clip(confidence,0.,1.)*clip((len(points)-2)/3,0.,1.)
    return .226+point+weight*((1-blend)*recent+blend*long)*1.9*(-np.expm1(-times/1.9))

def sight(camera,target,obstacle):
    """Distance from the obstacle centre to the finite viewing segment."""
    ray=target-camera
    offset=obstacle-camera
    along=np.clip((offset*ray.conjugate()).real/np.maximum(abs(ray)**2,1.e-9),0.,1.)
    return abs(offset-along*ray)

def optimize(options,slack,desired,prev_turn,left,right,future,obstacle,turn_limit):
    """Direct shooting MPC. Score 6 continuations per admissible first
    input. Execute only the first tick, then replan from the next scan."""
    costs=np.full(len(options),np.inf)
    idx=np.flatnonzero(slack>=0.)
    if not len(idx):return costs,0
    nominal,aim=desired
    u,b=np.array(options)[idx].T
    # First 0.4 s, then either continue, straighten, hook or slow to turn.
    v=np.repeat(u,6);w=np.repeat(b,6)
    follow_v=np.column_stack((u,u*0+nominal,u*0+nominal,u*0+nominal,.48*u,.48*u)).ravel()
    follow_w=np.column_stack((b,b*0,b*0+.42,b*0-.42,b*0+.68,b*0-.68)).ravel()
    follow_w=np.clip(follow_w,-turn_limit,turn_limit)
    z=np.zeros_like(v,dtype=complex);direction=z+1.
    l=v*0+left;r=v*0+right
    score=.035*(follow_w-w)**2+.07*(follow_v-v)**2
    for j,target in enumerate(future):
        if j==4:v,w=follow_v,follow_w
        nl,nr=wheels(l,r,v,w,.1)
        half=np.exp((r-l+nr-nl)*(.025j/.422))
        z+=.025*(l+r+nl+nr)*direction*half
        direction*=half*half
        l,r=nl,nr
        camera=z+.226*direction
        rel=(target-camera)*direction.conjugate()
        err=abs(rel)-.19-1.2
        bearing=abs(np.angle(rel))
        penalty=1.85*np.minimum(abs(err),2.)**2+2.8*np.maximum(0.,-err)**2
        penalty+=.43*bearing**2+14.*np.maximum(0.,bearing-.46)**2
        if obstacle is not None:
            gap=sight(camera,target,obstacle)
            penalty+=24.*np.maximum(0.,.34-gap)**2
            # Approximate the remembered surface and swept chassis for
            # continuation cost. H checks the first command against the scan.
            q=(obstacle-z)*direction.conjugate()
            edge=np.hypot(np.maximum(0.,abs(q.real)-.25),np.maximum(0.,abs(q.imag)-.24))
            penalty+=135.*np.maximum(0.,.37-edge)**2
        score+=penalty*(.24 if j==len(future)-1 else .052)
    costs[idx]=score.reshape(-1,6).min(axis=1)+.68*abs(nominal-u)+.31*abs(b-aim)+.14*abs(b-prev_turn)+4.8*np.maximum(0.,.075-slack[idx])
    return costs,len(score)

class LocalPlan(H):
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
        point=tr.p if fresh else complex(*xy)
        future=forecast(t.mem.path,now,point,conf)
        costs,count=optimize(options,slack,(v,w),n.last_angular,self.l,self.r,future,p,n.angular_limit)
        self.stats['mpc_calls']+=1
        self.stats['sequences']+=count
        self.stats['forecast_ticks']+=int(abs(future[-1]-future[0])>1.e-6)
        self.stats['visibility_ticks']+=int(p is not None and count>0)
        def cost(j):
            stall=.42 if options[j][0]<.015 and v>.1 and dist>1.5 else 0.
            return costs[j]+stall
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




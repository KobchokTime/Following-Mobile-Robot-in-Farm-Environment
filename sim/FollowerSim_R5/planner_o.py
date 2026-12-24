"""O / offline H+P. Body-frame sensor history, no simulator state or identity labels."""
import math
import numpy as np
from l_variants import (TrialPlan,BaselineScore,clip,quality,close_gap,chase_speed,
                        tangent,detour,loc,robust_velocity,predict,wheels,lane)
from identity_d import limit

def breadcrumb(trail,now,speed):
    """Resample the confirmed polyline by forward arc length. Do not join gaps."""
    path=[]
    for ts,p in reversed(trail):
        if now-ts>4.8 or (path and (path[-1][0]-ts>.35 or abs(p-path[-1][1])>.45)):break
        if now-ts>=.12:path.append((ts,p))
    pts=[p for _,p in reversed(path) if p.real>0. and abs(p.imag)<1.25]
    if len(pts)<3:return None
    # Choose the nearest segment in front and interpolate a speed-dependent lookahead.
    first=min(range(len(pts)),key=lambda i:abs(pts[i]))
    p=pts[first]
    distance=clip(.67+.43*max(0.,speed),.67,1.05)-abs(p)
    if distance<0:return p if p.real<1.35 else None
    for q in pts[first+1:]:
        step=abs(q-p)
        if step>.001 and step>=distance:return p+(q-p)*distance/step
        distance-=step;p=q
    return p if p.real>.42 else None

class OcclusionMemory(BaselineScore):
    """Use last observed speed and earlier heading only to rank eligible matches."""
    def forecast(self,now):
        dt=clip(now-self.path[-1][0],0.,3.2)
        recent=limit(self.v,1.15)
        if abs(recent)<.1:return self.anchor
        axis=self.long if abs(self.long)>.16 else recent
        cruise=axis/abs(axis)*min(1.,.6*abs(axis)+.4*abs(recent))
        # Carry the observed turn, relaxing toward the older direction as uncertainty grows.
        tau=clip(.55/max(.35,abs(recent)),.48,1.25)
        return self.anchor+cruise*dt+(recent-cruise)*(tau*(1-math.exp(-dt/tau)))

    def score(self,p,now):
        original=super().score(p,now)
        if original is None:return None
        age=now-self.path[-1][0]
        weight=.23*max(0.,1.-age/4.)
        return (1.-weight)*original+weight*min(1.4,abs(p-self.forecast(now)))

def rollout(vs,ws,left,right,person,velocity,waypoint):
    """Score 1.1 s of wheel-limited trajectories with predicted range and path error."""
    v=np.asarray(vs,float);w=np.asarray(ws,float)
    l,r=left,right
    yaw=np.zeros_like(v);pos=np.zeros_like(v,dtype=complex)
    penalty=yaw.copy();worst=yaw.copy();curves=[]
    for i in range(1,12):
        nl,nr=wheels(l,r,v,w,.1)
        rot=.05*(r-l+nr-nl)/.422
        pos+=.025*(l+r+nl+nr)*np.exp(1j*(yaw+rot*.5))
        yaw+=rot;l,r=nl,nr
        curves.append(pos.copy())
        axis=np.exp(1j*yaw)
        ray=person+.1*i*velocity-pos-.226*axis
        gap=np.abs(ray)-.19
        err=np.abs(gap-1.2)
        angle=np.abs(np.angle(ray*axis.conj()))
        if i<=6:worst=np.maximum(worst,angle)
        penalty+=.1*(1.55*np.maximum(0.,err-.30)+.36*err+
                      .56*np.minimum(1.,np.maximum(0.,err-.26)/.12)+
                      1.25*np.maximum(0.,angle-.53))
    # Length of the detour including distance remaining to the last confirmed trail.
    if waypoint is not None:
        residual=waypoint-pos
        penalty+=.36*np.abs((residual*axis.conj()).imag)
        penalty+=.24*np.maximum(0.,np.abs(pos)+np.abs(residual)-abs(waypoint))
    return worst,penalty,np.asarray(curves)

class LocalPlan(TrialPlan):
    def __init__(self,t,steer):
        super().__init__(t,steer,'P')
        t.mem=OcclusionMemory()
        previous=t.match
        def match(now):
            previous(now)
            if not isinstance(t.mem,OcclusionMemory):t.mem=OcclusionMemory()
            if t.mem.start is not None:self.stats['occluded_ticks']+=1
        t.match=match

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
        person=tr.p+.226 if tr else complex(*xy)+.226
        velocity=robust_velocity(t.mem.path)
        self.display['goal']=loc(person+.55*velocity)
        if not active:
            self.release.reset()
            actual=self.passthrough(v,w,xy,angle,at_edge=at_edge)
            if boosted:self.record(now,'catch',orig,actual,5.)
            return actual
        waypoint=breadcrumb(t.mem.trail,now,n.v_wheels)
        if waypoint is not None:
            self.stats['breadcrumb']+=1
            self.display['crumb']=loc(waypoint)
        else:
            waypoint=lane(t.mem.trail,now)
        if waypoint is not None:self.stats['path_memory']+=1
        self.display['mode']='EXIT'
        if p is not None:
            self.stats['plan']+=1
            guard=tangent(p,self.side,.60+.23*clip((p.real-1.)/.75,0.,1.))
            if p.real<.30:guard=0.
            if waypoint is not None and p.real>.32:
                heading=math.atan2(waypoint.imag,waypoint.real)
                # Prefer the observed walker's path, bounded by the obstacle tangent.
                w+=clip(.52*(1.7*heading-w),-.21,.21)
                w=clip(w,-n.angular_limit,n.angular_limit)
            def route(side):
                a=tangent(p,side,.60)
                contact=max(.08,math.sqrt(max(0.,abs(p)**2-.60**2)))*complex(math.cos(a),math.sin(a))
                return [loc(contact),loc(p+.7-side*.62j)]
            self.display.update(mode='BYPASS',path=route(self.side),alt=route(-self.side),obstacle=loc(p))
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
        bearing,penalty,curves=rollout(vs,ws,self.l,self.r,person,limit(velocity,1.),waypoint)
        self.stats['optimized_ticks']+=1
        self.stats['outside_fov']+=int(np.sum(bearing>.60))
        def cost(j):
            u,b=options[j]
            # Penalise approaching the inflated footprint and prolonged
            # stationary selection when the target is already too far away.
            stall=.42 if abs(u)<.015 and v>.1 and dist>1.5 else 0.
            return (2.2*abs(v-u)+abs(b-w)+.18*abs(b-n.last_angular)
                    +4.3*max(0.,.068-slack[j])+stall+penalty[j])
        def hold(reason):
            self.stats[reason]+=1
            self.stats['hold']+=1
            self.decisions.append([round(now,2),reason,round(float(max(slack)),6)])
            return self.record(now,'hold',orig,(0.,0.),float(max(gaps)))
        # A zero from the corridor limiter may be specific to a single arc.
        # Check alternatives without overriding any rate or scan-age limit.
        order=sorted((j for j,h in enumerate(slack) if h>=0.),key=lambda j:(bearing[j]>.60,cost(j)))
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
        if (u,b)==options[j]:curve=curves[:,j]
        else:curve=rollout([u],[b],self.l,self.r,person,velocity,waypoint)[2][:,0]
        self.display['curve']=[loc(q) for q in curve]
        self.stats['selected_arc']+=1
        if held:self.stats['releases']+=1
        if j:self.stats['reroute']+=1
        self.decisions.append([round(now,2),'release' if held else 'go',round(extra,6)])
        return self.record(now,'bypass',orig,(u,b),gap)








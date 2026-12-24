"""P. Simulation-only branch of TrialPlan('P') (H + Path Memory).
All inputs are local tracking, range and command history, never world poses.
"""
import math
import numpy as np
from l_variants import (TrialPlan,quality,tangent,clip,close_gap,chase_speed,detour,
                        robust_velocity,loc,lane,predict,outlook)

def clearance_radius(x,speed,risk):
    base=.60+.23*clip((x-1.)/.75,0.,1.)
    return base+(.024+.052*clip(speed/.85,0.,1.)+.044*risk)*clip((2.55-x)/1.15,0.,1.)

def approach_cap(p,request,speed,delay,decel,risk):
    # Reach a lower speed before the front corner comes alongside the obstacle.
    # Solve v*delay + (v^2 - exit^2)/(2*a) <= available longitudinal distance.
    if p is None or p.real<.04 or abs(p.imag)>.90 or request<=0:return request
    a=max(.05,decel*(1-.12*risk))
    lag=delay+.10+.04*risk
    passage=.46-.075*risk
    distance=max(0.,p.real-.51)
    cap=math.sqrt((a*lag)**2+passage**2+2*a*distance)-a*lag
    cap=max(passage,cap)
    tight=clip((.81-abs(p.imag))/.25,0.,1.)
    if max(request,speed)*lag+max(0.,speed**2-passage**2)/(2*a)>distance:
        cap=max(passage,cap-.04*risk)
    return min(request,cap+(1.-tight)*.34)

class LocalPlan(TrialPlan):
    def __init__(self,t,steer):
        super().__init__(t,steer,'P')
        self.held_since=None
        self.retreat_end=-10.
        self.retry_after=-10.
        self.escape_count=0
        self.last_call=-10.
        self.telemetry={}

    def command(self,v,w,xy,angle,at_edge):
        t=self.tracker;n=self.ctrl;now=self.last
        if now-self.last_call>.15:
            self.held_since=None
            self.retreat_end=-10.
        self.last_call=now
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
            self.held_since=None
            self.retreat_end=-10.
            self.release.reset()
            actual=self.passthrough(v,w,xy,angle,at_edge=at_edge)
            if boosted:self.record(now,'catch',orig,actual,5.)
            return actual
        waypoint=lane(t.mem.trail,now) if 'P' in self.arm else None
        if waypoint is not None:self.stats['path_memory']+=1
        self.display['mode']='EXIT'
        speed=max(0.,n.v_wheels,(self.l+self.r)*.5)
        radius=None
        if p is not None:
            self.stats['plan']+=1
            radius=clearance_radius(p.real,speed,self.risk)
            self.stats['adaptive_clearance']+=1
            guard=tangent(p,self.side,radius)
            if p.real<.30:guard=0.
            if waypoint is not None and p.real>.32:
                heading=math.atan2(waypoint.imag,waypoint.real)
                # Prefer the observed walker's path, bounded by the obstacle tangent.
                w+=clip(.52*(1.7*heading-w),-.21,.21)
                w=clip(w,-n.angular_limit,n.angular_limit)
            def route(side):
                a=tangent(p,side,radius)
                contact=max(.08,math.sqrt(max(0.,abs(p)**2-radius**2)))*complex(math.cos(a),math.sin(a))
                return [loc(contact),loc(p+.7-side*(radius+.02)*1j)]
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
        requested=v
        v=approach_cap(p,v,speed,n.latency_s,n.max_decel,self.risk)
        if v<requested-1e-6:self.stats['braking_ticks']+=1
        scan=[(x,y) for x,y in n.scan_xy if -.99<x<1.7 and abs(y)<1.3]
        if p is not None and self.memory_only:
            # A conservative virtual scan of the remembered surface for clearance only.
            for a in np.linspace(0,2*math.pi,32,endpoint=False):
                scan.append((p.real-.226+.21*math.cos(a),p.imag+.21*math.sin(a)))
        self.stats['terrain_ticks']+=int(self.risk>.25)
        speeds=(v,.78*v,.50*v,.25*v,0.)
        turns=(w,0.,-.10,.10,-.22,.22,-.45,.45,-.72,.72)
        options=list(dict.fromkeys((u,clip(b,-n.angular_limit,n.angular_limit)) for u in speeds for b in turns))
        # After sustained blockage, offer a bounded straight reverse. Keep the H
        # footprint, reaction + braking, stale scan, corridor and release gates.
        continuing=now<self.retreat_end
        stuck=(self.held_since is not None and now-self.held_since>=.60-1e-6
               and now>=self.retry_after and self.escape_count<2
               and max(abs(self.l),abs(self.r),abs(n.v_wheels))<.055)
        rear=any(x<-.5 for x,y in n.scan_xy)
        can_try=(stuck or continuing) and rear and fresh and dist>1.5 and p is not None and p.real>-.10 and v>=0.
        reverse_index=None
        if can_try:
            reverse_index=len(options)
            options.append((-.14,0.))
            self.stats['recovery_probes']+=1
        elif continuing:self.retreat_end=-10.
        meta=dict(radius=radius,request=requested,cap=v,risk=self.risk,probe=bool(can_try),reverse=False)
        self.telemetry[round(now*10)]=meta
        vs,ws=zip(*options)
        def paths(vs,ws):
            return predict(scan,vs,ws,self.l,self.r,n.latency_s,n.max_decel,self.risk)
        gaps,slack=paths(vs,ws)
        self.stats['predictions']+=len(options)
        self.stats['margin_reject']+=int(np.sum((gaps>=.083)&(slack<0)))
        bearing,penalty=outlook(vs,ws,self.l,self.r,person,velocity,p,waypoint,'V' in self.arm)
        self.stats['visibility_ticks']+=int('V' in self.arm)
        self.stats['outside_fov']+=int(np.sum(bearing>.60))
        def cost(j):
            u,b=options[j]
            # Penalise approaching the inflated footprint and prolonged
            # stationary selection when the target is already too far away.
            stall=.42 if abs(u)<.015 and v>.1 and dist>1.5 else 0.
            return (2.2*abs(v-u)+abs(b-w)+.18*abs(b-n.last_angular)
                    +4.3*max(0.,.068-slack[j])+stall+penalty[j])
        def hold(reason):
            if self.held_since is None:self.held_since=now
            self.stats[reason]+=1
            self.stats['hold']+=1
            self.decisions.append([round(now,2),reason,round(float(max(slack)),6)])
            return self.record(now,'hold',orig,(0.,0.),float(max(gaps)))
        # A zero from the corridor limiter may be specific to a single arc.
        # Check alternatives without overriding any rate or scan-age limit.
        order=sorted((j for j,h in enumerate(slack) if h>=0.),key=lambda j:(bearing[j]>.60,cost(j)))
        if self.release.held:order.sort(key=lambda j:slack[j]<.010)
        if can_try:order.sort(key=lambda j:j!=reverse_index)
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
        self.held_since=None
        if j==reverse_index and u<0.:
            if not continuing:
                self.retreat_end=now+.95
                self.retry_after=now+2.4
                self.escape_count+=1
                self.stats['recovery_starts']+=1
            self.stats['reverse_ticks']+=1
            meta['reverse']=True
            self.display['mode']='RETREAT'
        else:self.retreat_end=-10.
        if held:self.stats['releases']+=1
        if j:self.stats['reroute']+=1
        self.decisions.append([round(now,2),'release' if held else 'go',round(extra,6)])
        return self.record(now,'bypass',orig,(u,b),gap)

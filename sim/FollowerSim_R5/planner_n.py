"""N simulation. Extend the P-only arm, using compensated tracks and scans."""
import math
import numpy as np
from l_variants import TrialPlan, lane, tangent, quality, close_gap, chase_speed, detour, outlook, clip, predict, loc, robust_velocity

GAP=1.09

def anticipate(p,side,speed):
    # Quintic lateral offset at the obstacle with zero slope and curvature
    # at both ends. Recalculate the reference in the current body frame.
    length=max(.75,p.real)
    offset=clip(p.imag-side*.655,-.75,.75)
    def point(u):
        return complex(length*u,offset*(10*u**3-15*u**4+6*u**5))
    look=clip(.70+.55*speed,.72,1.18)
    q=point(min(1.,look/length))
    curvature=2*q.imag/max(.10,abs(q)**2)
    return curvature,[loc(point(i/12)) for i in range(1,13)]

def prepare(v,dist,pace,closing_speed,delay,decel,limit):
    # Only request additional forward speed with headroom to the lower band.
    if v<=0 or dist<=GAP or decel<=0 or pace<.15:return v
    reserve=dist-.96-max(0.,closing_speed)*(delay+.1)
    bound=math.sqrt(2*decel*max(0.,reserve))
    return max(v,min(limit,v+.14,pace+1.12*(dist-GAP),bound))

def smooth(previous,desired,speed,dt):
    # Curvature in rad/m. Limit change per metre plus a low-speed allowance.
    change=(.65+1.05*abs(speed))*dt
    return previous+clip(desired-previous,-change,change)

class LocalPlan(TrialPlan):
    def __init__(self,tracker,steer):
        super().__init__(tracker,steer,'P')
        self.last_arc=-10.
        self.kappa=0.

    def choose(self,now,angle):
        p=super().choose(now,angle)
        if p is not None:return p
        # Additional look-ahead for stationary returns in the projected lane.
        candidates=[]
        t=self.tracker
        axis=complex(math.cos(angle),math.sin(angle))
        for key,tr in t.tracks.items():
            if key==t.target or tr.last!=now or t.static.get(key,0)<8:continue
            if abs(tr.v)>.22 or not .18<tr.w<.53:continue
            q=tr.p+.226
            lateral=(q*axis.conjugate()).imag
            if 2.55<=q.real<=3.35 and abs(lateral)<.78 and abs(q.imag)<.95:
                candidates.append((abs(q),key,q,lateral))
        if not candidates:return None
        _,self.obstacle,self.anchor,dy=min(candidates,key=lambda a:a[0])
        self.side=1 if (self.anchor.imag if abs(self.anchor.imag)>.12 else dy)>0 else -1
        self.memory_only=False
        self.stats['early_lock']+=1
        return self.anchor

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
        velocity=robust_velocity(t.mem.path)
        speed=max(0.,n.v_wheels,(self.l+self.r)*.5)
        pre=False
        if p is not None and p.real>.95 and not self.memory_only and conf>=.65 and abs(angle)<.37:
            # Target's surface gap and projected approach in the compensated frame.
            radial=(velocity*(tr.p/max(abs(tr.p),.01)).conjugate()).real
            if radial>.15 and dist<1.58:
                pre=True
                self.stats['pre_ticks']+=1
                request=prepare(v,dist,radial,speed-radial,n.latency_s,n.max_decel,n.max_linear_speed)
                if request>v+1e-6:self.stats['pre_boost']+=1
                v+=conf*(request-v)
                self.display['gap_set']=GAP
        boosted=v>orig+1e-6
        if boosted:self.stats['catch_request']+=1
        person=tr.p+.226 if tr else complex(*xy)+.226
        self.display['goal']=loc(person+.55*velocity)
        if not active:
            self.release.reset()
            actual=self.passthrough(v,w,xy,angle,at_edge=at_edge)
            if boosted:self.record(now,'catch',orig,actual,5.)
            return actual
        waypoint=lane(t.mem.trail,now) if 'P' in self.arm else None
        if waypoint is not None:self.stats['path_memory']+=1
        self.display['mode']='EXIT'
        k_ref=None
        if p is not None:
            self.stats['plan']+=1
            radius=.60+.14*clip((p.real-.9)/1.4,0.,1.)
            guard=tangent(p,self.side,radius)
            if p.real>.42:
                k_ref,curve=anticipate(p,self.side,speed)
                self.display.update(curve=curve,radius=round(radius,4))
                self.stats['preview_ticks']+=1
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
            self.display.update(mode='PRE-GAP' if pre else ('PREVIEW' if p.real>=2.55 else 'BYPASS'),path=route(self.side),alt=route(-self.side),obstacle=loc(p))
            if p.real>-.39:
                if k_ref is not None:
                    blend=.55*clip((p.real-.6)/1.1,0.,1.)
                    w=(1.-blend)*w+blend*clip(max(v,.25)*k_ref,-.48,.48)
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
        # Smooth reference curvature. Retain all fallback arcs, including
        # hard stops, and check the actual limited command against H's sweep.
        ds=now-self.last_arc
        self.last_arc=now
        blend_speed=max(.25,abs(v))
        if ds>.16 or ds<=0:self.kappa=n.last_angular/max(.25,speed)
        self.kappa=smooth(self.kappa,clip(w/blend_speed,-1.55,1.55),speed,.1)
        target_w=clip(blend_speed*self.kappa,-n.angular_limit,n.angular_limit)
        self.display['kappa']=round(float(self.kappa),4)
        self.stats['curve_ticks']+=1
        scan=[(x,y) for x,y in n.scan_xy if -.99<x<1.7 and abs(y)<1.3]
        if p is not None and self.memory_only:
            # A conservative virtual scan of the remembered surface for clearance only.
            for a in np.linspace(0,2*math.pi,32,endpoint=False):
                scan.append((p.real-.226+.21*math.cos(a),p.imag+.21*math.sin(a)))
        self.stats['terrain_ticks']+=int(self.risk>.25)
        speeds=(v,.78*v,.50*v,.25*v,0.)
        turns=(target_w,w,0.,-.10,.10,-.22,.22,-.45,.45,-.72,.72)
        options=list(dict.fromkeys((u,clip(b,-n.angular_limit,n.angular_limit)) for u in speeds for b in turns))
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
            continuity=abs(b/max(.25,abs(u))-self.kappa)
            return (2.2*abs(v-u)+.43*abs(b-w)+.57*abs(b-target_w)+.17*continuity+.18*abs(b-n.last_angular)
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
        self.kappa=b/max(.25,abs(u))
        if held:self.stats['releases']+=1
        if j:self.stats['reroute']+=1
        self.decisions.append([round(now,2),'release' if held else 'go',round(extra,6)])
        return self.record(now,'bypass',orig,(u,b),gap)







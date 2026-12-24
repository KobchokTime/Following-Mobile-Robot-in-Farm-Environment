"""M: simulation-only P variant with route reserve, exit pace, progress monitoring."""
import math
import numpy as np
from collections import deque
from l_variants import TrialPlan, lane, tangent, quality, close_gap, chase_speed, detour, outlook, clip, predict, loc, robust_velocity

def reserve(p,speed,turn,risk,memory):
    """Preferred lateral centre distance. The H footprint test is independent."""
    approach=clip((p.real-.74)/1.05,0.,1.)
    return .60+.155*approach+.045*clip(abs(speed)/.85,0.,1.)+.035*clip(risk,0.,1.)+.025*min(1.,abs(turn)/.8)+.022*memory

def exit_speed(v,d,pace,turn,current,latency,decel,limit):
    if v<=0 or d<=1.32 or decel<=0:return v
    free=max(0.,d-1.20-max(0.,current)*latency)
    braking=math.sqrt(2.*decel*free)
    request=min(limit-.211*abs(turn),braking,clip(pace,.25,limit)+1.65*(d-1.20))
    return max(v,request)

class Progress:
    def __init__(self):
        self.samples=deque(maxlen=7)
        self.until=-10.
    def update(self,t,p,dist,speed):
        if p is None or dist<=1.5 or (self.samples and t-self.samples[-1][0]>.16):
            self.samples.clear()
            self.until=-10.
        if p is None or dist<=1.5:return False
        self.samples.append((t,abs(p),abs(speed)))
        if len(self.samples)>=5 and t-self.samples[0][0]>=.39:
            if abs(abs(p)-self.samples[0][1])<.065 and max(x[2] for x in list(self.samples)[-4:])<.18:
                self.until=t+.75
        return t<=self.until

class LocalPlan(TrialPlan):
    def __init__(self,tracker,steer):
        super().__init__(tracker,steer,'P')
        self.progress=Progress()
        self.exit_until=-10.
        self.passing=False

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
        # Trigger only after a tracked obstacle passes the rear of the chassis.
        if p is not None:
            self.passing=True
            self.exit_until=-10.
        elif self.passing:
            self.passing=False
            self.exit_until=now+8.
        if now<=self.exit_until and conf>=.55 and dist>1.32 and abs(angle)<.46:
            self.stats['exit_ticks']+=1
            speed=max(n.v_wheels,(self.l+self.r)*.5)
            request=exit_speed(v,dist,abs(tr.v),w,speed,n.latency_s+.08*self.risk,n.max_decel,n.max_linear_speed)
            # Restore the confirmed request progressively, including when P already
            # requested some extra speed. Re-apply the controller limit below.
            if request>v+1e-6:
                self.stats['exit_boost']+=1
                v+=min(1.,conf+.25)*(request-v)
            self.display['mode']='CATCH'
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
        waypoint=lane(t.mem.trail,now) if 'P' in self.arm else None
        if waypoint is not None:self.stats['path_memory']+=1
        if self.display['mode']=='SCAN':self.display['mode']='EXIT'
        replan=self.progress.update(now,p,dist,(self.l+self.r)*.5)
        if replan:self.stats['replan_ticks']+=1
        if p is not None:
            self.stats['plan']+=1
            radius=reserve(p,(self.l+self.r)*.5,w,self.risk,self.memory_only)
            self.stats['adaptive_clearance']+=1
            self.display['radius']=round(float(radius),4)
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
                return [loc(contact),loc(p+.7-side*radius*1j)]
            self.display.update(mode='REPLAN' if replan else 'BYPASS',path=route(self.side),alt=route(-self.side),obstacle=loc(p))
            if p.real>-.39:
                desired=clip(1.85*guard,-.55,.55)
                if abs(angle)>.38 and self.side*angle>0:desired=self.side*max(0.,self.side*desired)
                if self.side*w>self.side*desired:w=desired
                # Limit inward yaw while the axle approaches the obstacle.
                if p.real<1.25 and recovered and self.side*w>0:
                    w=self.side*min(self.side*w,.12)
            if replan:
                # Recompute a short escape arc on the committed side, tangent to
                # the newly measured obstacle, and test finer crawl speeds.
                aim=tangent(p,self.side,radius+.04) if p.real>.16 else 0.
                w=clip(1.8*aim,-.55,.55)
                self.display['aim']=round(float(w),4)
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
        if replan:
            speeds=tuple(dict.fromkeys([min(v,a) for a in (.24,.16,.10,.06,.035)]+[0.]))
            turns=turns+tuple(np.linspace(-.55,.55,17).tolist())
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
            if replan:
                return (abs(u-min(.18,v))+abs(b-w)*.45+.13*abs(b-n.last_angular)
                        +5.*max(0.,.055-slack[j])+stall+penalty[j])
            return (2.2*abs(v-u)+abs(b-w)+.18*abs(b-n.last_angular)
                    +5.2*max(0.,.080+.018*self.risk-slack[j])+stall+penalty[j])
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
        if held:self.stats['releases']+=1
        if replan:self.stats['replan_go']+=1
        if j:self.stats['reroute']+=1
        self.decisions.append([round(now,2),'release' if held else 'go',round(extra,6)])
        return self.record(now,'bypass',orig,(u,b),gap)







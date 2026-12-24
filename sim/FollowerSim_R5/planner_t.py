"""T. R-I tracking and motion gates, sensor-local planning in the simulator."""
from r_variants import (Variant,curve_speed,envelope,exit_plan,quality,tangent,clip,close_gap,
    chase_speed,detour,robust_velocity,loc,lane,predict,outlook,clearance_radius,
    approach_cap,math,np)
from identity_d import limit,unit
from planner_f import wheels

def hidden_path(mem,now):
    """Integrate a decaying lateral deviation in the ego-compensated frame."""
    age=now-mem.path[-1][0]
    if age<0 or age>3.6:return []
    drift=limit(mem.v,.95)
    cruise=limit(mem.long if abs(mem.long)>.16 else drift,.85)
    def forecast(t):
        return mem.anchor+.226+cruise*t+(drift-cruise)*(.68*(1.-math.exp(-t/.68)))
    return [forecast(age+dt) for dt in (0.,.35,.70)]

def catch_time(v,w,gap,pace,coast,lag,decel,cap,risk):
    """Earliest feasible closure at steady pace plus an allowance for braking."""
    if v<=0 or gap<=1.20 or decel<=0:return v,None
    pace=clip(pace,.05,.82)
    debt=max(0.,gap-1.20+(pace-coast)*lag)
    wheel=max(0.,cap-.211*abs(w))
    room=max(0.,gap-1.02-coast*lag)
    ceiling=min(wheel,math.sqrt(2*decel*room))
    if debt<=.01 or ceiling<=pace:return v,None
    horizon=max(.62+.35*risk+.2*abs(w),debt/(ceiling-pace))
    request=min(ceiling,pace+debt/horizon)
    return max(v,request),horizon+lag

def route_cost(vs,ws,left,right,p,side,goal,risk):
    """Differential-drive arcs plus a remaining path via a same-side tangent."""
    v=np.asarray(vs,float);w=np.asarray(ws,float)
    xy=np.zeros(len(v),complex);yaw=np.zeros_like(v);length=np.zeros_like(v)
    l,r=left,right
    for _ in range(11):
        l,r=wheels(l,r,v,w,.1)
        dh=(r-l)*(.1/.422)
        d=.05*(l+r)
        xy+=d*np.exp(1j*(yaw+.5*dh))
        length+=np.abs(d)
        yaw+=dh
    gate=complex(p.real+.12,p.imag-side*(.765+.04*risk))
    remaining=np.abs(goal-xy)
    # Do not charge a route through a waypoint that is already behind the axle.
    if gate.real>0:
        remaining=np.where(xy.real<gate.real,np.abs(gate-xy)+abs(goal-gate),remaining)
    total=length+remaining
    eta=1.1+remaining/np.maximum(.32,.74-.13*np.abs(w)-.08*risk)
    cost=.36*(total-total.min())+.58*(eta-eta.min())
    return cost,gate,total,eta

class LocalPlan(Variant):
    def __init__(self,t,steer):
        super().__init__(t,steer,'I')
        self.returned=-20.
        self.exit_pace=0.
        match=t.match
        def track(now):
            # Compute a separate planning hypothesis. BaselineScore alone decides ID.
            mem=t.mem
            pred=hidden_path(mem,now) if mem.start is not None else []
            match(now)
            if t.mem is not mem:
                self.returned=-20.
            elif mem.start is not None:
                self.returned=-20.
                pred=hidden_path(mem,now)
                if pred:
                    self.display.update(hidden=loc(pred[0]),forecast=[loc(q) for q in pred],
                        occluded_s=round(now-mem.start,2))
                    self.stats['forecast_ticks']+=1
            elif pred:
                tr=t.tracks.get(t.target)
                if tr and tr.last==now and abs(tr.p+.226-pred[0])<.80:
                    self.returned=now
                    self.exit_pace=clip(abs(pred[-1]-pred[0])/.70,0.,.85)
                    self.stats['forecast_matches']+=1
        t.match=track

    def command(self,v,w,xy,angle,at_edge):
        t=self.tracker;n=self.ctrl;now=self.last
        dt=clip(now-self.last_call,0.,1.)
        self.coast=max(0.,self.coast-dt*n.max_decel*(.68-.12*self.risk),
                       (self.l+self.r)*.5,n.v_wheels)
        if now-self.last_call>.15:
            self.held_since=None
            self.retreat_end=-10.
        self.last_call=now
        p=self.choose(now,angle)
        if p is not None:
            self.until=now+.65
            self.detour_until=now+6.
            if p.real<.04:self.catch_until=now+8.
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
        lag,decel=envelope(self.coast,self.risk,n.latency_s,n.max_decel)
        velocity=robust_velocity(t.mem.path)
        pace=.55*abs(tr.v)+.45*abs(velocity) if tr else abs(velocity)
        use_path=bool(fresh and conf>=.55 and now-self.returned<1.4 and near)
        if use_path:
            mix=.45*(1.-(now-self.returned)/1.4)
            pace+=mix*(self.exit_pace-pace)
            self.stats['path_used']+=1
        catch=bool((now<self.catch_until or (near and recovered)) and fresh and conf>=.55
                   and dist>1.24 and abs(angle)<.55 and v>0 and now>=self.retreat_end
                   and (p is None or p.real<.04 or now-self.returned<1.4))
        profile=dict(catch=catch,coast=float(self.coast),lag=float(lag),decel=float(decel),
                     exit=False,from_path=use_path)
        self.extra[round(now*10)]=profile
        if catch:
            self.stats['post_catch']+=1
            before=v
            v,eta=catch_time(v,w,dist,pace,self.coast,lag,decel,n.max_linear_speed,self.risk)
            profile.update(ttc=eta,added=v-before,pace=pace,debt=dist-1.2)
            if v>before+1e-6:self.stats['post_boost']+=1
        boosted=v>orig+1e-6
        if boosted:self.stats['catch_request']+=1
        person=tr.p+.226 if tr else complex(*xy)+.226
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
        exiting=bool(now<self.exit_until and now>=self.retreat_end and p is not None and p.real>-.32)
        if exiting:
            waypoint,far=exit_plan(p,self.side)
            profile.update(exit=True,route=[loc(waypoint),loc(far)])
            self.stats['exit_ticks']+=1
            self.display.update(path=profile['route'],mode='REPLAN')
            # Unwind once the axle is alongside. Avoid swinging the rear inward.
            aim=clip(1.35*math.atan2(waypoint.imag,waypoint.real),-.46,.46) if p.real>.18 else 0.
            w=clip(self.side*min(self.side*w,self.side*aim),-n.angular_limit,n.angular_limit)
        # Keep R-I early entry and continuous speed planning.
        profile.update(early=False,lead=False,curve=False)
        future_turn=w
        if p is not None and not exiting and now>=self.retreat_end and v>0:
            if self.omit!='E' and p.real>=2.55:
                profile['early']=True
                self.stats['early_ticks']+=1
                # Aim onto a parallel path early, avoiding a sharp late steering pulse.
                offset=clip(p.imag-self.side*.83,-.82,.82)
                aim=clip(2.1*offset/max(1.6,p.real-.32),-.39,.39)
                if abs(angle)<.36:w=self.side*min(self.side*w,self.side*aim)
                profile['entry']=loc(complex(p.real,offset))
        if p is None or abs(p)<1.12:
            if conf<.55:v=min(v,.59)
            if self.memory_only and not catch:
                self.stats['memory_commands']+=1
                v=min(v,.57)
            v=detour(v,dist,w,n.max_linear_speed)
            if v>.59:self.stats['pace_ticks']+=1
        if (self.omit!='S' and p is not None and v>0 and fresh and conf>=.55 and not exiting
                and not self.memory_only and now>=self.retreat_end and dist>1.15):
            prev=self.profile_v if now-self.profile_time<.16 else max(.0,speed)
            smooth=curve_speed(v,w,future_turn,prev,dt,dist,pace,speed,lag,decel,
                               n.max_linear_speed,self.risk)
            profile.update(curve=True,before=v,smooth=smooth,preview=future_turn)
            v=smooth
            self.stats['curve_ticks']+=1
        requested=v
        v=approach_cap(p,v,self.coast,lag,decel,self.risk)
        if p is not None:
            self.stats['momentum_ticks']+=1
            # Do not instantly release P's cap at the axle when the rear is still tight.
            if abs(p.real)<.65 and abs(p.imag)<.64 and v>0:
                v=min(v,.31+.14*clip((abs(p.imag)-.54)/.10,0.,1.))
        if exiting and v>0:v=min(v,.39)
        if v<requested-1e-6:self.stats['braking_ticks']+=1
        if profile["curve"]:
            self.profile_v=max(0.,v)
            self.profile_time=now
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
            return predict(scan,vs,ws,self.l,self.r,lag,decel,self.risk)
        gaps,slack=paths(vs,ws)
        self.stats['predictions']+=len(options)
        self.stats['margin_reject']+=int(np.sum((gaps>=.083)&(slack<0)))
        bearing,penalty=outlook(vs,ws,self.l,self.r,person,velocity,p,waypoint,'V' in self.arm)
        self.stats['visibility_ticks']+=int('V' in self.arm)
        self.stats['outside_fov']+=int(np.sum(bearing>.60))
        if p is not None and fresh and conf>=.55 and not exiting and not continuing and v>0:
            heading=unit(velocity) if abs(velocity)>.16 else unit(person)
            goal=person+heading*(clip(pace,.1,.85)*1.1-1.20)
            goal=complex(max(goal.real,p.real+.6,.65),goal.imag)
            rc,gate,travel,eta=route_cost(vs,ws,self.l,self.r,p,self.side,goal,self.risk)
            penalty=penalty+rc
            profile.update(optimized=True,gate=loc(gate),aim=loc(goal),
                route_m=np.round(travel,4).tolist(),eta_s=np.round(eta,4).tolist())
            self.stats['optimized_ticks']+=1
        # Extra cost on narrow approaches helps select a wider path before braking.
        budget=.068+.043*clip(self.coast/.85,0.,1.)*(1.+.6*self.risk)
        def cost(j):
            u,b=options[j]
            # Penalise approaching the inflated footprint and prolonged
            # stationary selection when the target is already too far away.
            stall=.42 if abs(u)<.015 and v>.1 and dist>1.5 else 0.
            return (2.2*abs(v-u)+abs(b-w)+.18*abs(b-n.last_angular)
                    +(.58*abs(b-future_turn) if profile['lead'] and p.real<-.30 else 0.)
                    +(.35*abs(u-speed) if profile['curve'] else 0.)
                    +4.3*max(0.,budget-slack[j])+stall+penalty[j]
                    +(.65*abs(b-w)+.8*max(0.,.12-slack[j]) if exiting else 0.))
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
                self.exit_until=self.retreat_end+2.7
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

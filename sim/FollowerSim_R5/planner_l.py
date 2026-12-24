"""L / simulation. H braking with target-path and camera-aware arc selection."""
import math
import numpy as np
from planner_g import quality, tangent, clip, close_gap, chase_speed, detour
from planner_f import wheels
from planner_h import LocalPlan as H, predict
from planner_k_motion import Grid, loc
from identity_d import robust_velocity

def lane(trail,now):
    # Pick a previously measured point ahead of the axle, not the latest person pose.
    choices=[(abs(p.real-.89),p) for stamp,p in trail
             if .15<=now-stamp<=4.8 and .45<p.real<1.5 and abs(p.imag)<1.]
    if not choices:return None
    choices.sort(key=lambda pair:pair[0])
    near=[p for err,p in choices[:5] if err<=choices[0][0]+.14]
    return sum(near)/len(near)

def outlook(vs,ws,left,right,person,velocity,obstacle,waypoint):
    # Three future camera rays per wheel-limited candidate, in current chassis frame.
    v,w=np.asarray(vs),np.asarray(ws)
    yaw=np.zeros_like(v,dtype=float)
    pos=np.zeros_like(v,dtype=complex)
    l,r=left,right
    worst=yaw.copy();shadow=yaw.copy()
    for i in range(1,7):
        l,r=wheels(l,r,v,w,.1)
        step=(r-l)*(.1/.422)
        pos+=.05*(r+l)*np.exp(1j*(yaw+step/2))
        yaw+=step
        if i%2:continue
        unit=np.exp(1j*yaw)
        camera=pos+.204*unit
        ray=person+velocity*(.1*i)-camera
        worst=np.maximum(worst,np.abs(np.angle(ray*unit.conj())))
        if obstacle is not None:
            rel=(obstacle-camera)*ray.conj()/np.maximum(.001,np.abs(ray))
            cross=(rel.real>0)&(rel.real<np.abs(ray)-.15)
            shadow=np.maximum(shadow,np.where(cross,np.maximum(0,.245-abs(rel.imag)),0.))
    deviation=0. if waypoint is None else abs(((waypoint-pos)*np.exp(-1j*yaw*.54)).imag)
    return worst, 2.8*np.maximum(0,worst-.46)+.82*shadow+.76*deviation

class LocalPlan(H):
    def __init__(self,tracker,steer):
        super().__init__(tracker,steer)
        self.hud={}
        self.grid=Grid([])

    def update(self,now,before,cur,dx):
        super().update(now,before,cur,dx)
        self.grid=Grid(self.tracker.node.scan_points)
        self.stats['grid_scans']+=1
        self.display={'mode':'SCAN'}
        tick=round(now*10)
        if tick%2==0:
            self.display['cells']=self.grid.packed()
            self.hud[tick//2]=self.display

    def plan(self,v,w,xy,angle,at_edge=False):
        u,b=super().plan(v,w,xy,angle,at_edge)
        self.display['cmd']=[round(float(u),4),round(float(b),4)]
        if self.display['mode']=='SCAN':self.display['mode']='FOLLOW'
        if self.decisions and self.decisions[-1][0]==round(self.last,2):
            self.display['gate']=self.decisions[-1][1]
        return u,b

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
        bearing,penalty=outlook(vs,ws,self.l,self.r,person,velocity,p,waypoint)
        self.stats['visibility_ticks']+=1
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
        if held:self.stats['releases']+=1
        if j:self.stats['reroute']+=1
        self.decisions.append([round(now,2),'release' if held else 'go',round(extra,6)])
        return self.record(now,'bypass',orig,(u,b),gap)




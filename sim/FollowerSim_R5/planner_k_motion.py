"""K • Simulation only. H command checks plus a sensor-local bypass planner."""
import base64
import math
import numpy as np
from planner_h import LocalPlan as H, predict
from planner_g import quality, tangent, clip, close_gap, chase_speed, detour

def loc(p):
    return [round(float(p.real),3),round(float(p.imag),3)]

class Grid:
    """40 x 40 cells in chassis coordinates. Zero is unobserved.
    Repaint from each scan so moving people leave no occupied trails."""
    def __init__(self,scan):
        self.cells=np.zeros((40,40),dtype=np.uint8)
        if not scan:return
        a,r=np.asarray(scan,float).T
        good=np.isfinite(a)&np.isfinite(r)&(r>.03)
        a,r=a[good],r[good]
        rays=np.exp(1j*a)
        lengths=np.arange(0.,4.5,.08)
        d=rays[:,None]*lengths
        self.mark(.226+d[lengths<r[:,None]],1)
        self.mark(.226+rays*r,2)

    def mark(self,points,value):
        i=np.floor(points.real*10).astype(int)+6
        j=np.floor(points.imag*10).astype(int)+20
        ok=(i>=0)&(i<40)&(j>=0)&(j<40)
        self.cells[i[ok],j[ok]]=value

    def packed(self):
        # Four two-bit cells per byte.
        a=self.cells.reshape(-1,4)
        return base64.b64encode((a[:,0]+4*a[:,1]+16*a[:,2]+64*a[:,3]).tobytes()).decode()

    def motion(self,center,velocity,speed):
        # Project the current track's measured surface, in the scan frame,
        # for the route score only. Never remove returns from braking checks.
        self.target=center
        self.velocity=velocity/max(1.,abs(velocity)/1.2)
        self.pace=clip(speed,.25,.85)

    def score(self,path):
        i=np.floor(path.real*10).astype(int)+6
        j=np.floor(path.imag*10).astype(int)+20
        known=(i>=0)&(i<40)&(j>=0)&(j<40)
        unseen=(~known)|(self.cells[i.clip(0,39),j.clip(0,39)]==0)
        a,b=np.where(self.cells==2)
        if not len(a):return .15*unseen.mean()
        obs=(a-5.5)*.1+1j*(b-19.5)*.1
        # Soft cost for the inflated footprint. Full H scan checks still
        # constrain all commands, including direct, slow and recovery arcs.
        residual=path[:,None]-obs
        if hasattr(self,'target'):
            tracked=np.abs(obs-self.target)<.30
            if np.any(tracked):
                arrival=np.cumsum(np.abs(np.diff(path,prepend=0j)))/self.pace
                # Limit motion extrapolation to 1.6 s, with a soft cost on
                # distant points whose current position is uncertain.
                horizon=np.minimum(arrival,1.6)
                residual[:,tracked]-=self.velocity*horizon[:,None]
        gap=np.abs(residual).min(axis=1)
        return .15*unseen.mean()+32*max(0.,.39-gap.min())**2+4*np.maximum(0.,.48-gap).mean()

def routes(grid,p,goal,preferred,replan):
    """Choose a shoulder waypoint and an exit on either side of a landmark.
    Rank both sides before commitment. Do not cut across the return at close range."""
    candidates=[]
    for side in (preferred,-preferred):
        best=None
        for width in ((.67,.76,.88) if replan else (.64,.73)):
            yaw=tangent(p,side,width)
            direction=complex(math.cos(yaw),math.sin(yaw))
            along=math.sqrt(max(.04,abs(p)**2-width**2))
            shoulder=direction*along
            if abs(p)<width or p.real<.32:
                shoulder=complex(max(.24,p.real),p.imag-side*width)
            exit_pt=shoulder+.58+.15j*clip(goal.imag-shoulder.imag,-1.,1.)
            path=np.r_[np.linspace(.08*shoulder,shoulder,18),np.linspace(shoulder,exit_pt,9)[1:]]
            turn=math.atan2(shoulder.imag,shoulder.real)
            score=grid.score(path)+.75*abs(turn)+.35*abs(exit_pt-goal)
            score+=24*max(0.,.58-np.abs(path-p).min())**2
            if side!=preferred:score+=.18 if replan else .65
            if best is None or score<best[0]:best=(float(score),side,shoulder,exit_pt,turn)
        candidates.append(best)
    if p.real>1.05:candidates.sort(key=lambda a:a[0])
    return candidates

class Stall:
    def __init__(self):
        self.last=-10.
        self.since=None
        self.until=-10.
    def update(self,now,blocked,distance,speed):
        if now-self.last>.16 or distance<=1.5:
            self.since=None
            self.until=-10.
        self.last=now
        if blocked and distance>1.5 and abs(speed)<.08:
            if self.since is None:self.since=now
            if now-self.since>=.5-1.e-6:self.until=now+.7
        else:self.since=None
        return now<=self.until

class LocalPlan(H):
    def __init__(self,tracker,steer):
        super().__init__(tracker,steer)
        self.stall=Stall()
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
        goal=complex(*xy)+.226
        if fresh:
            self.grid.motion(tr.p+.226,tr.v*conf,max(v,n.v_wheels))
            goal=tr.p+.226+tr.v*(.55*conf)
            self.display['goal']=[round(float(goal.real),3),round(float(goal.imag),3)]
        blocked=bool(self.decisions and self.decisions[-1][1] in ('blocked','confirm')
                     and now-self.decisions[-1][0]<.16)
        recover=self.stall.update(now,blocked,dist,n.v_wheels) and active
        if recover:self.stats['replan_ticks']+=1
        waypoint=None
        if p is not None and p.real>.02:
            a,b=routes(self.grid,p,goal,self.side,recover)
            self.side=a[1]
            waypoint=a[4]
            self.stats['route_pairs']+=1
            self.display.update(mode='REPLAN' if recover else 'BYPASS',
                path=[loc(a[2]),loc(a[3])],alt=[loc(b[2]),loc(b[3])],obstacle=loc(p))
        elif active:self.display['mode']='REPLAN' if recover else 'EXIT'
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
            if waypoint is not None:
                # Approach the selected waypoint, unwind as the axle draws level.
                mix=clip((p.real-.16)/.46,0.,1.)*(.90 if recover else .62)
                guard+=mix*(waypoint-guard)
                if self.side*angle>.44:guard=max(0.,self.side*guard)*self.side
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
        if recover:
            # Re-evaluate creeping turns and fine angular steps, still
            # subject to H's rate, spin, braking and clearance tests.
            speeds=tuple(dict.fromkeys((*speeds,min(v,.075),min(v,.15))))
            turns+=tuple(self.side*q for q in (-.80,-.58,-.34,-.16,-.06,.06,.16,.34,.58,.80))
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
            align=0.
            if waypoint is not None and p.real>.30 and abs(angle)<.45:
                align=(.65 if recover else .18)*abs(b-clip(1.8*waypoint,-.65,.65))
            return (align+2.2*abs(v-u)+abs(b-w)+.18*abs(b-n.last_angular)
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
        if recover:self.stats['replan_go']+=1
        if held:self.stats['releases']+=1
        if j:self.stats['reroute']+=1
        self.decisions.append([round(now,2),'release' if held else 'go',round(extra,6)])
        return self.record(now,'bypass',orig,(u,b),gap)




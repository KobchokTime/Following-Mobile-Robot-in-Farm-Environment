"""D: track continuation behind a persistent foreground return, simulation only.
No robot pose, reference trajectory, target label, seed, or scene as input.
"""
from collections import deque
from statistics import median
from math import atan2
import identity_c as base
import steering
from rough_fusion import Observation

def unit(p):
    return p/max(abs(p),.000001)
def limit(v,max_speed):
    return v/max(1.,abs(v)/max_speed)
def robust_velocity(history):
    # Estimate displacement over separated samples rather than adjacent noisy scans.
    if len(history)<3:return 0j
    t,p=history[-1]
    v=[(p-q)/(t-s) for s,q in history if .19<t-s<.65]
    if not v:return 0j
    return limit(complex(median(z.real for z in v),median(z.imag for z in v)),1.45)

class Memory:
    def __init__(self):
        self.path=deque(maxlen=26)
        self.start=None
        self.screen=None
        self.v=0j
        self.long=0j
        self.candidate=None
        self.count=0
        self.seen=-10.
        self.anchor=0j
        self.side=1
    def shift(self,z,dx):
        def shift_loc(p):return (p+.226-dx)*z-.226
        self.path=deque(((s,shift_loc(p)) for s,p in self.path),maxlen=26)
        if self.start is not None:
            self.anchor=shift_loc(self.anchor)
            self.screen=shift_loc(self.screen)
            self.v*=z;self.long*=z
    def begin(self,now,screen):
        self.start=now
        self.anchor=self.path[-1][1]
        self.screen=screen
        self.v=robust_velocity(self.path)
        older=[(t,p) for t,p in self.path if .8<=now-t<=2.3]
        if len(older)>=5:
            self.long=limit((older[-1][1]-older[0][1])/(older[-1][0]-older[0][0]),1.25)
        else:self.long=robust_velocity(list(self.path)[:-6])
        self.side=1 if (screen*unit(self.long or self.anchor).conjugate()).imag>=0 else -1
        self.candidate=None;self.count=0;self.seen=-10.
    def predicted(self,now):
        dt=max(0.,now-self.path[-1][0])
        # Straight continuation and a return toward the earlier walking heading.
        coast=self.anchor+self.v*min(dt,2.1)
        bend=self.anchor+self.v*min(dt,.95)+self.long*max(0.,dt-.95)
        resume=self.anchor+self.long*dt
        return coast,bend,resume
    def score(self,p,now):
        dt=now-self.path[-1][0]
        if not .0<=dt<=9. or abs(p-self.anchor)>.27+1.48*dt:return None
        if abs(p)<abs(self.screen)+.23 or abs(p-self.screen)<.35:return None
        axis=unit(self.long if abs(self.long)>.22 else self.anchor)
        delta=(p-self.anchor)*axis.conjugate()
        if delta.real<-.26 or self.side*delta.imag<-.27:return None
        err=min(abs(p-a) for a in self.predicted(now))
        return err if err<min(2.4,.27+.79*dt) else None
    def confirm(self,now,key):
        self.count=self.count+1 if key==self.candidate and .05<now-self.seen<.16 else 1
        self.seen=now;self.candidate=key
        return self.count>=2

class Continuity(base.Identity):
    def __init__(self,bus):
        super().__init__(bus)
        self.mem=Memory()
        self.logs=[]
        self.static={}
        self.ego_speed=0.
        self.prev_marks=[]
        self.vision=deque(maxlen=7)
    def integrate(self,now):
        landmarks=steering.landmarks(self.node.scan_points)
        self.ego_speed+=max(-.10,min(.10,self.ctrl.last_linear-self.ego_speed))
        dx=self.ego_speed*.1
        rot=base.align(self.prev_marks,landmarks,dx)
        self.prev_marks=landmarks
        self.mem.shift(rot,dx)
        super().integrate(now)
        for k,tr in self.tracks.items():
            if tr.last==now:
                self.static[k]=max(0,min(25,self.static.get(k,0)+(1 if abs(tr.v)<.22 else -3)))
        for k in list(self.static):
            if k not in self.tracks:
                del self.static[k]
    def blocker(self,now):
        h=self.mem.path
        if len(h)<8 or now-h[-1][0]>.31:return None
        q=h[-1][1];v=robust_velocity(h)
        bearing=unit(q+.24*v)
        cand=[]
        for k,tr in self.tracks.items():
            if k==self.target or self.static.get(k,0)<5 or now-tr.last>.11:continue
            p=tr.p;rel=p*bearing.conjugate()
            if .35<rel.real<abs(q)-.23 and abs(rel.imag)<.35 and .32<abs(p-q)<2.5:
                cand.append((abs(rel.imag),p))
        return min(cand,key=lambda a:a[0])[1] if cand else None
    def visual_evidence(self,tr,now):
        hits=set()
        for ts,tid,sim,delta,ang,height in self.vision:
            if now-ts>.85 or tid is None or sim<.46 or delta>32:continue
            if not tr.path:continue
            t,p=min(tr.path,key=lambda a:abs(a[0]-ts))
            if abs(t-ts)>.125 or height<min(125,190/(abs(p)+.2)):continue
            if abs(atan2(p.imag,p.real)-ang)<.135:hits.add(ts)
        return len(hits)
    def match(self,now):
        mem=self.mem
        target=self.tracks.get(self.target)
        if target is None:return super().match(now)
        if mem.start is None and (target.last!=now or target.w<.14 or now-self.last_pub>.16):
            screen=self.blocker(now)
            if screen is not None:
                mem.begin(now,screen)
                self.stats['memory_start']+=1
        if mem.start is None:return super().match(now)
        # The last confirmed location stays fixed in the compensated frame.
        # No extrapolated range is sent to the controller.
        for (stamp,tid,vec,height),data in self.pending:
            sim=max(float(v@vec) for v in self.gallery)
            delta=abs(complex(data[3],data[4])-self.template)
            self.vision.append((stamp,tid,sim,delta,atan2(320-data[0],457.),height))
            self.stats['reid_compare']+=1
        self.pending=[]
        options=[]
        for k,tr in self.tracks.items():
            if tr.last!=now or tr.w<.14 or self.static.get(k,0)>5:continue
            score=mem.score(tr.p,now)
            if score is None:continue
            a=atan2(tr.p.imag,tr.p.real)
            if abs(a)>.725:continue
            if any(abs(q-a)<.045 and r<abs(tr.p)-.43 for q,r in self.node.scan_points):continue
            seen=self.visual_evidence(tr,now)
            if now-self.last_cam>self.node.lidar_max and seen<2:continue
            if now-mem.start>1.8 and seen<1 and tr.key!=self.target:continue
            options.append((score-.22*min(2,seen)-.12*(k==self.target),k,seen))
        options.sort()
        if options and (len(options)==1 or options[1][0]-options[0][0]>.17):
            _,key,hits=options[0]
            if mem.confirm(now,key):
                self.target=key
                if hits:self.last_cam=now
                self.stats['trajectory_return']+=1
                self.stats['visual_return']+=int(hits>0)
                self.logs.append([round(now,2),'return',key,hits])
                mem.start=None
                self.new_id=None
                return
        if now-mem.start>9.:
            self.stats['trajectory_timeout']+=1
            self.mem=Memory()
            return
        self.stats['predict']+=1
        self.logs.append([round(now,2),'search',*[ [round(x.real,3),round(x.imag,3)] for x in (mem.anchor,*mem.predicted(now))]])
    def scan(self):
        now=self.node.now_sec()
        # Hold a pending, unverified match out of the normal C publisher.
        self.integrate(now);self.match(now)
        tr=self.tracks.get(self.target)
        if self.mem.start is not None:
            self.stats['search']+=1
            self.trace.append([round(now,2),'search',self.target,self.byte,len(self.tracks)])
            return
        if tr and tr.last==now and tr.w>=.14 and now-self.last_cam<=self.node.lidar_max:
            angle=atan2(tr.p.imag,tr.p.real)
            if abs(angle)>.733 or any(abs(a-angle)<.045 and r<abs(tr.p)-.43 for a,r in self.node.scan_points):
                screen=self.blocker(now)
                if screen is not None:
                    self.mem.begin(now,screen)
                    self.stats['memory_start']+=1
                    self.stats['search']+=1
                    self.trace.append([round(now,2),'search',self.target,self.byte,len(self.tracks)])
                    return
        self.publish_current(now,tr)
        if tr and self.last_pub==now:
            if self.mem.path and now-self.mem.path[-1][0]>.35:self.mem.path.clear()
            self.mem.path.append((now,tr.p))
    def publish_current(self,now,tr):
        state='wait'
        if tr:
            angle=atan2(tr.p.imag,tr.p.real)
            dist=abs(tr.p)-.19
            # Do not report an extrapolation as a measurement. Continue predicting
            # the hidden track separately from nearer returns on the same ray.
            blocked=any(abs(a-angle)<.045 and r<dist-.24 for a,r in self.node.scan_points)
            if not self.ctrl.initialized and not self.ctrl.init_dist_min<=dist<=self.ctrl.init_dist_max:
                self.target=None;self.gallery=[];self.byte=None;self.template=None
                state='wait'
            elif now-self.last_cam>self.node.lidar_max:state='camera_timeout'
            elif blocked:state='covered'
            elif tr.last!=now:state='coast'
            elif tr.w<.14 or abs(angle)>base.radians(42):state='partial'
            else:
                if now-self.last_pub>.35 and self.last_pub>=0:self.stats['reacquired']+=1
                cx=max(0,min(639,round(320-457*base.math.tan(angle))))
                self.node.publish_synced(cx,240,dist,cx*9//640,0.)
                self.last_pub=now
                state='joint' if now-self.last_cam<.31 else 'scan_only'
        self.stats[state]+=1
        self.trace.append([round(now,2),state,self.target,self.byte,len(self.tracks)])
def attach(trial):
    c=Continuity(trial.bus)
    advance=trial.advance
    def delayed(detection):
        boxes,pts=detection
        assert len(c.features)==len(pts)
        tagged=[]
        for row,feat in zip(pts,c.features):
            v=Observation(row);v.feature=feat;tagged.append(v)
        advance((boxes,tagged))
    trial.advance=delayed
    return c


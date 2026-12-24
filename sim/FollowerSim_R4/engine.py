from physics import ROOT, mj, np, model, ground, scan
from pipeline import Bus
from math import cos,sin,atan2,hypot,radians,tan
import math
DEFAULT={'gap':1.2,'gain':1.5,'turn':2.5,'speed':.85,'accel':1.,'delay':.2,'noise':.01,'pace':.55,'ff':1.,'grip':.85,'mass':16.}
limits=dict(gap=(.5,2.2),gain=(.1,4),turn=(.2,6),speed=(.2,1.4),accel=(.2,2),delay=(0,.6),noise=(0,.1),pace=(.2,1),ff=(0,2),grip=(.15,1.2),mass=(8,32))
DEFAULT['brake']=.8
limits['brake']=(.3,2.5)
DEFAULT.update(spring=3600,damping=145,rough=26)
limits.update(spring=(1800,7000),damping=(25,300),rough=(0,42))
def path(scene,pace):
    x,y=1.246,0.
    out=[]
    for i in range(601):
        t=i*.05
        heading=0.
        if scene=='bend':heading=radians(53)*max(0,min(1,(t-8)/4))
        if scene=='slalom':heading=.65*sin((t-1)*.53)
        v=pace if 1<=t<24 and not (scene=='stop' and 8<=t<13) else 0
        out.append((x,y,heading,v))
        x+=v*.05*cos(heading);y+=v*.05*sin(heading)
    return out
def validate(scene='slalom',params=None):
    if scene not in ('straight','stop','slalom','bend','loss'):raise ValueError('unknown route')
    p=DEFAULT|dict(params or {})
    for k,v in p.items():
        a,b=limits[k]
        if type(v) not in (float,int) or not a<=v<=b:raise ValueError(k)
    return p

class Trial:
    def __init__(self,scene,p,full=False):
        self.p=p=validate(scene,p)
        self.scene=scene;self.full=full;self.i=0
        self.bus=Bus(p);self.m=m=model(p);self.d=d=mj.MjData(m)
        for _ in range(200):mj.mj_step(m,d)
        mj.mj_forward(m,d)
        self.rest=d.ten_length.copy()
        self.indices=[m.jnt_qposadr[m.joint(k).id] for k in ('axleL','axleR','armL','armR')]
        self.rng=np.random.default_rng(42)
        self.frames=[];self.pending={};self.wl=self.wr=0.;self.contact=False
        self.route=path(scene,p['pace']);self.amp=p['rough']*.001
        self.nobs=self.nhit=0;self.boxes=[];self.sparse=[]
    def pose(self):
        d=self.d;tx,ty,h,v=self.route[self.i]
        return [self.i*.05,*d.qpos[:7],atan2(d.xmat[1,3],d.xmat[1,0]),tx,ty,h,v]
    def advance(self,detection=None):
        p=self.p;d=self.d;bus=self.bus
        for _ in range(4):
            i=self.i
            if i>600:break
            pose=self.pose()
            t,x,y,z,*_=pose;yaw,tx,ty,h,v=pose[8:]
            dx=tx-x-.226*cos(yaw);dy=ty-y-.226*sin(yaw)
            gap=hypot(dx,dy)-.2
            a=atan2(dy*cos(yaw)-dx*sin(yaw),dx*cos(yaw)+dy*sin(yaw))
            if i%4==0:
                self.nobs+=1
                if self.full:
                    self.boxes,centroids=detection
                else:
                    cx=max(0,min(639,round(320-320*tan(a)/tan(radians(35)))))
                    centroids=[[cx,240,cx*9//640,128,128]] if abs(a)<radians(35) and gap<=7.8 else []
                if self.scene=='loss' and 10<=t<14:centroids=[];self.boxes=[]
                self.seen=bool(centroids);self.nhit+=int(self.seen)
                self.pending[i+round(p['delay']*20)]=centroids
            if i%2==0:
                ranges=scan(d,tx,ty,self.amp,p['noise'],self.rng)
                self.sparse=[[j,round(r,3)] for j,r in enumerate(ranges) if math.isfinite(r) and r>.08]
            else:ranges=None
            nf=bus.nf
            bus.tick(i,ranges,self.pending.pop(i,[]))
            fused=bus.latest.get('/target_fused_prob')
            if nf!=bus.nf:self.lastfix=t
            fresh=fused is not None and t-self.lastfix<=.35
            vel=bus.cmd.linear.x;w=bus.cmd.angular.z
            speed=d.qvel[0]*cos(yaw)+d.qvel[1]*sin(yaw)
            self.contact=self.contact or gap<=.034
            node=bus.controller
            state='CONTACT' if self.contact else 'LOST' if node.stale_stopped else 'WAIT' if not node.initialized else 'HOLD' if abs(vel)<.015 and abs(w)<.03 else 'TRACK'
            if self.contact:vel=w=0.
            il,ir,al,ar=self.indices
            row=pose+[gap,speed,a,vel,w,d.qpos[il],d.qpos[ir],self.wl,self.wr,int(self.seen),fused.data[2] if fresh else None]
            roll=atan2(d.xmat[1,7],d.xmat[1,8])
            extra=[d.qpos[al],d.qpos[ar],*((self.rest-d.ten_length)*1000),roll*180/math.pi,
                   fused.data[6] if fresh else None,max([b[4] for b in self.boxes],default=0)/1000 if self.full else None,
                   int(bus.nf!=nf),len(self.sparse)]
            rnd=lambda seq:[round(float(f),6) if f is not None else None for f in seq]
            self.frames.append(rnd(row)+[state]+rnd(extra)+[self.boxes if i%4==0 else None,self.sparse if i%2==0 else None])
            self.i+=1
            if i==600:break
            step=.0025*p['accel']
            def ramp(prev,req):
                return max(-p['speed'],min(p['speed'],prev+max(-step,min(step,req-prev))))
            for sub in range(20):
                self.wl=ramp(self.wl,vel-.211*w);self.wr=ramp(self.wr,vel+.211*w)
                d.ctrl[:]=[self.wl/.065,self.wr/.065]
                mj.mj_step(self.m,d)
            mj.mj_forward(self.m,d)
    def result(self):
        p=self.p;frames=self.frames
        e=[f[13]-p['gap'] for f in frames]
        score=dict(rmse=math.sqrt(sum(x*x for x in e)/len(e)),minimum=min(e)+p['gap'],lost=sum(not f[22] for f in frames[:-1])*.05,
             band=100*sum(abs(x)<=.2 for x in e)/len(e),contact=self.contact,images=self.nobs,hits=self.nhit,fused=self.bus.nf,
             travel=max(abs(f[j]) for f in frames for j in (27,28)),roll=max(abs(f[29]) for f in frames))
        return dict(scene=self.scene,p=p,frames=frames,score=score,dt=.05,full=self.full)
def run(scene='slalom',params=None):
    trial=Trial(scene,params)
    while trial.i<=600:trial.advance()
    return trial.result()

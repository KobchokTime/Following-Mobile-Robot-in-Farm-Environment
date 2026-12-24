"""Model C. Operates only on timestamped detections, camera crops and the local scan bus."""
import sys, math
from pathlib import Path
from types import SimpleNamespace as NS
from collections import Counter,deque
from math import cos,sin,atan2,hypot,radians
from statistics import median
from functools import lru_cache
import steering
from rough_fusion import Observation
DEPS=Path(__file__).resolve().parent/'identity_deps'
sys.path.insert(0,str(DEPS))
MODEL=DEPS/'person-reidentification-retail-0288.xml'
@lru_cache(None)
def encoder():
    import openvino as ov
    net=ov.Core().compile_model(str(MODEL),'CPU',config={'INFERENCE_NUM_THREADS':2,'ENABLE_CPU_PINNING':False})
    assert list(net.input().shape)==[1,3,256,128] and list(net.output().shape)==[1,256]
    return net

class Visual:
    def __init__(self):
        from ultralytics.trackers.byte_tracker import BYTETracker
        self.tracker=BYTETracker(NS(track_high_thresh=.42,track_low_thresh=.24,
            new_track_thresh=.44,track_buffer=60,match_thresh=.85,fuse_score=False),frame_rate=5)
        self.net=encoder()
    def extract(self,jpg,boxes,stamp):
        import cv2,numpy as np
        img=cv2.imdecode(np.frombuffer(jpg,np.uint8),cv2.IMREAD_COLOR)
        raw=np.asarray(boxes,dtype=np.float32).reshape(-1,5)
        wh=raw[:,2:4]-raw[:,:2]
        tracks=self.tracker.update(NS(xywh=np.hstack((raw[:,:2]+wh/2,wh)),
                                     conf=raw[:,4]/1000,cls=np.zeros(len(boxes))))
        ids={int(v[-1]):int(v[4]) for v in tracks}
        out=[]
        for i,(l,u,r,b,prob) in enumerate(boxes):
            desc=None
            if b-u>=75 and r-l>=20:
                crop=cv2.resize(img[max(0,u):b,max(0,l):r],(128,256))
                vec=self.net(crop.transpose(2,0,1)[None].astype(np.float32))[0].ravel()
                desc=vec/max(float(np.linalg.norm(vec)),1e-8)
            out.append((stamp,ids.get(i),desc,b-u))
        return out

def bodies(points):
    # Split at depth discontinuities. Fit torso centres to partial visible arcs.
    groups=[]
    for a,d in sorted(points):
        if d<.22 or d>6 or abs(a)>2:continue
        if not groups or a-groups[-1][-1][0]>.022 or abs(d-groups[-1][-1][1])>.13:groups.append([])
        groups[-1].append((a,d))
    for g in groups:
        if len(g)<5:continue
        a=(g[0][0]+g[-1][0])/2
        r=median(d for q,d in g[len(g)//4:-max(1,len(g)//4)])
        width=2*r*sin(a-g[0][0])
        if not .095<=width<=.57:continue
        if max(d for q,d in g)-min(d for q,d in g)>.36:continue
        # A narrow visible crescent shifts the midpoint away from the true centre.
        close=sorted(g,key=lambda p:p[1])[:max(3,len(g)//4)]
        mid=median(q for q,d in close)
        a=.65*a+.35*mid if width<.28 else a
        yield complex(cos(a),sin(a))*(r+.19),width

def align(prev,cur,dx):
    rate=steering.scan_yaw(prev,cur,dx,.1)
    angle=rate*.1 if rate is not None else 0.
    z=complex(cos(angle),-sin(angle))
    return z
class Track:
    def __init__(self,key,loc,now,width):
        self.key=key;self.p=loc;self.v=0j;self.last=now;self.w=width;self.n=1
        self.path=deque(maxlen=9)
    def predict(self,z,dx):
        self.p=(self.p+.1*self.v-dx+.226)*z-.226
        self.v*=z
    def observe(self,p,w,now):
        dt=max(.1,now-self.last)
        residual=p-self.p
        self.v+=.32*residual/dt
        self.v/=max(1.,abs(self.v)/1.65)
        self.last=now;self.p=p;self.w=w;self.n+=1

class Identity:
    def __init__(self,bus):
        self.node=bus.sync
        self.ctrl=bus.controller
        self.stats=Counter();self.trace=[];self.visual=Visual()
        self.tracks={};self.key=0;self.target=None;self.prev=[]
        self.gallery=[];self.byte=None;self.pending=[];self.last_cam=-10.;self.choice=None
        self.last_pub=-10.;self.template=None;self.new_id=None;self.confirm=0
        self.speed=0.;self.features=[]
        subs=bus.sub['/target_centroid_sector']
        subs[subs.index(self.node.cb_yolo)]=self.box
        self.node.on_track_timer=self.scan
    def box(self,msg):
        feature=msg.data.feature
        if feature[2] is not None:self.pending.append((feature,msg.data))
    def integrate(self,now):
        cur=steering.landmarks(self.node.scan_points)
        self.speed+=max(-.10,min(.10,self.ctrl.last_linear-self.speed))
        dx=.1*self.speed
        z=align(self.prev,cur,dx)
        self.prev=cur
        for k,tr in list(self.tracks.items()):
            tr.predict(z,dx)
            if now-tr.last>2.5 and k!=self.target:del self.tracks[k]
        found=list(bodies(self.node.scan_points))
        pairs=[]
        for k,tr in self.tracks.items():
            gap=now-tr.last
            for i,(p,w) in enumerate(found):
                dist=abs(p-tr.p)
                if dist<min(.82,.14+.60*gap):
                    pairs.append((dist+.075*gap+.04*abs(w-tr.w),k,i))
        used=set()
        for _,k,i in sorted(pairs):
            tr=self.tracks[k]
            if i in used or tr.last==now:continue
            tr.observe(*found[i],now)
            used.add(i)
        for i,(p,w) in enumerate(found):
            if i not in used and w>.16:
                self.key+=1;self.tracks[self.key]=Track(self.key,p,now,w)
        for tr in self.tracks.values():
            if tr.last==now:tr.path.append((now,tr.p))
    def match(self,now):
        obs,self.pending=self.pending,[]
        options=[]
        for (stamp,tid,vec,height),data in obs:
            angle=atan2(320-data[0],457.0)
            sim=max((float(v@vec) for v in self.gallery),default=1.)
            chroma=complex(data[3],data[4])
            delta=abs(chroma-self.template) if self.template is not None else 0.
            if self.gallery:self.stats['reid_compare']+=1
            if self.gallery and (sim<.38 or delta>43):
                self.stats['reid_reject']+=1
                continue
            for tr in self.tracks.values():
                if not tr.path or now-tr.last>.21:continue
                tm,p=min(tr.path,key=lambda v:abs(v[0]-stamp))
                if abs(tm-stamp)>.11:continue
                r=abs(p)-.19
                diff=abs(atan2(p.imag,p.real)-angle)
                if diff>(.24 if self.target is None else .175) or height<min(125,205/(r+.4)):continue
                if self.target is None:
                    if not (.50<=r<=1.0 and abs(angle)<=radians(15)):continue
                    if tr.last!=now or not self.ctrl.init_dist_min<=abs(tr.p)-.19<=self.ctrl.init_dist_max:continue
                elif tr.key!=self.target:
                    old=self.tracks[self.target];gap=now-old.last
                    if gap<.45 or sim<.68 or tid is None or delta>24:continue
                    if abs(tr.p-old.p)>min(1.8,.33+gap*.82) or tr.n<3:continue
                    if tid!=self.byte and sim<.78:continue
                same=self.byte is not None and tid==self.byte
                cost=diff+.16*(1-sim)+.001*delta-.045*same-.045*(tr.key==self.target)
                options.append((cost,tr,tid,vec,chroma,sim))
        if not options:return
        options.sort(key=lambda v:v[0])
        cost,tr,tid,vec,chroma,sim=options[0]
        if any(v[1]!=tr and v[0]<cost+.026 for v in options):
            self.stats['visual_ambiguous']+=1
            return
        if self.target is None:
            self.target=tr.key;self.gallery=[vec];self.template=chroma
            self.stats['lock']+=1
        elif self.target!=tr.key:
            if self.new_id!=(tid,tr.key) or now-self.confirm>.36:
                self.new_id=(tid,tr.key);self.confirm=now;return
            self.stats['reid_recovery']+=1
            self.target=tr.key
        elif len(self.gallery)<6 and tid==self.byte and tid and sim>.68 and len(obs)==1:
            self.gallery.append(vec)
        if tid is not None:
            self.stats['byte_match']+=int(tid==self.byte)
            self.byte=tid
        self.new_id=None;self.last_cam=now;self.stats['visual']+=1
    def scan(self):
        now=self.node.now_sec()
        self.integrate(now);self.match(now)
        tr=self.tracks.get(self.target)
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
            elif tr.w<.14 or abs(angle)>radians(42):state='partial'
            else:
                if now-self.last_pub>.35 and self.last_pub>=0:self.stats['reacquired']+=1
                cx=max(0,min(639,round(320-457*math.tan(angle))))
                self.node.publish_synced(cx,240,dist,cx*9//640,0.)
                self.last_pub=now
                state='joint' if now-self.last_cam<.31 else 'scan_only'
        self.stats[state]+=1
        self.trace.append([round(now,2),state,self.target,self.byte,len(self.tracks)])
def attach(trial):
    c=Identity(trial.bus)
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

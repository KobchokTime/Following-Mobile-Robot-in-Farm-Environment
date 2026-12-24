"""R5 simulation only. Track with live LaserScan and delayed YOLO detections."""
from collections import deque, Counter
from math import radians, atan2, hypot, cos, sin, isfinite
from statistics import median

def groups(points):
    # Reject thin posts and long or ragged ground arcs. Use the middle beams
    # rather than the single minimum return, which is sensitive to range noise.
    chunks=[]
    for angle,dist in sorted(points):
        if not (isfinite(dist) and .30<=dist<=7.5 and abs(angle)<radians(115)):
            continue
        if not chunks or angle-chunks[-1][-1][0]>radians(1.6) or abs(dist-chunks[-1][-1][1])>.15:
            chunks.append([])
        chunks[-1].append((angle,dist))
    for c in chunks:
        if len(c)<5:continue
        a,b=c[0][0],c[-1][0]
        n=len(c)//4
        r=median(x[1] for x in c[n:-n])
        if .16<=2*r*sin((b-a)/2)<=.65 and max(x[1] for x in c)-min(x[1] for x in c)<.34:
            yield (a+b)/2,r

def distance(a,r,b,s):
    return hypot(r*cos(a)-s*cos(b),r*sin(a)-s*sin(b))

class Observation(list):
    """Keep YOLO height attached to the same delayed centroid message."""

def same_box(a,b):
    # A person may be detected twice, e.g. full body and a cropped torso.
    w=max(0,min(a[2],b[2])-max(a[0],b[0]))
    h=max(0,min(a[3],b[3])-max(a[1],b[1]))
    area=lambda x:(x[2]-x[0])*(x[3]-x[1])
    union=area(a)+area(b)-w*h
    return union>0 and w*h/union>=.52 and abs((a[2]+a[0])-(b[2]+b[0]))<.55*min(a[2]-a[0],b[2]-b[0])

def annotate(boxes,centroids):
    if len(boxes)!=len(centroids):raise ValueError('Unpaired YOLO boxes')
    annotated=[]
    kept=[]
    for j in sorted(range(len(boxes)),key=lambda j:-boxes[j][4]):
        box=boxes[j]
        entry=Observation(centroids[j])
        entry.height=box[3]-box[1]
        entry.duplicate=any(same_box(box,v) for v in kept)
        if not entry.duplicate:kept.append(box)
        annotated.append(entry)
    return annotated

def attach(trial):
    tracker=ScanTrack(trial.bus.sync)
    original=trial.advance
    def advance(detection):
        boxes,centroids=detection
        original((boxes,annotate(boxes,centroids)))
    trial.advance=advance
    return tracker

class ScanTrack:
    def __init__(self,node):
        self.node=node
        self.original=node.try_sync_from_yolo
        self.functions=node.cb_yolo.__func__.__globals__
        self.pending=[]
        self.history=deque(maxlen=5)
        self.stats=Counter()
        self.confirm=None
        self.crowded_until=-1.
        self.need_image=False
        self.last_scan=None
        node.try_sync_from_yolo=self.camera
        node.on_track_timer=self.scan
        subs=node.bus.sub['/target_centroid_sector']
        subs[subs.index(node.cb_yolo)]=self.on_box

    def on_box(self,msg):
        # At VGA a 30 px tall box cannot explain a torso one metre away.
        # Apply only after normal image delivery and the simulated camera mask.
        if msg.data.duplicate:
            self.stats['duplicate']+=1
            return
        distance_m=self.history[-1][2] if self.history and self.node.gate.locked else 1.
        if msg.data.height < min(125, 210/(distance_m+.4)):
            self.stats['scale_reject']+=1
            return
        self.node.cb_yolo(msg)

    def camera(self,t,cx,cy,sector,chroma=None,hist=None):
        n=self.node
        if not n.gate.locked:
            self.original(t,cx,cy,sector,chroma,hist)
            if n.gate.locked and n.last_target is not None:
                self.need_image=False
                self.history.append((t,n.last_camera_bearing,n.last_target[3]))
                self.stats['lock']+=1
            return
        bearing=self.functions['camera_bearing_rad'](cx,n.image_width,n.camera_hfov_deg)
        self.pending.append((t,bearing,cy,chroma,hist))

    def scan(self):
        n=self.node
        now=n.now_sec()
        boxes,self.pending=self.pending,[]
        if not self.history or not n.gate.locked or n.scan_time is None:return
        if self.last_scan==n.scan_time or not 0<=now-n.scan_time<=.075:return
        self.last_scan=n.scan_time
        t,a,r=self.history[-1]
        dt=now-t
        if dt<.04:return
        age=now-n.last_camera_fix
        if dt>n.gate.unlock_after_s or age>n.lidar_max:
            n.gate.reset()
            self.history.clear()
            self.confirm=None
            self.stats['expired']+=1
            return
        # Allow brief chassis yaw impulses, but require range continuity.
        reacq=dt>.35
        angle_limit=min(radians(54),radians(9+100*dt))
        if now<n.gate.ambiguous_until: angle_limit=min(angle_limit,3*n.gate.sb)
        dr=min(1.8,.10+1.65*dt)
        possible=[(b,s) for b,s in groups(n.scan_points)
                  if abs(b-a)<=angle_limit and abs(s-r)<=dr]
        # The original gate also sets ambiguous_until during its initial
        # narrow lock window. Only actual conflicts warrant a publication hold.
        if len(possible)!=1 or now<self.crowded_until:
            if len(possible)>1:
                n.gate.note_crowded(now)
                self.crowded_until=n.gate.ambiguous_until
            self.confirm=None
            self.stats['ambiguous' if possible else 'missing']+=1
            return
        b,s=possible[0]
        # Compare with a short scan history instead of treating a delayed box
        # as the current steering direction. No delay, seed or pose oracle.
        window=[q for stamp,q,_ in self.history if now-stamp<=.36]+[b]
        nearby=[v for v in boxes if min(abs(v[1]-q) for q in window)<radians(11)]
        seen=[v for v in nearby if v[4] and n.gate.hists and
              n.gate.colour_cost(v[3],v[4])<=(n.gate.reacquire_colour_max if reacq else 2.)]
        if nearby and not seen:
            self.stats['colour_reject']+=1
            self.confirm=None
            return
        if len(seen)>1:
            n.gate.note_crowded(now)
            # A second box without a second scan cluster can be a split
            # detection. Hold until a unique camera match, keeping a narrow gate.
            self.need_image=True
            self.confirm=None
            self.stats['multiple_boxes']+=1
            return
        cy=n.last_target[1]
        if seen:
            stamp,_,cy,chroma,hist=seen[0]
            cost=n.gate.colour_cost(chroma,hist)
            if reacq:
                prior=self.confirm
                self.confirm=(stamp,b,s)
                if not prior or not .09<=stamp-prior[0]<=.32 or distance(b,s,*prior[1:])>.55:
                    return
                self.stats['reacquired']+=1
                n.gate.bearing_rate=n.gate.range_rate=0.
            if age>.35:self.stats['camera_back']+=1
            n.last_camera_fix=stamp
            n.last_camera_bearing=b
            if cost<=1.:n.gate._learn_colour(chroma,hist)
            self.stats['visual']+=1
        elif reacq or self.need_image:
            return
        else:
            self.stats['scan_only']+=1
        self.need_image=False
        self.confirm=None
        n.gate.accept_lidar(now,b,s)
        self.history.append((now,b,s))
        cx=self.functions['bearing_to_cx'](b,n.image_width,n.camera_hfov_deg)
        cx=max(0,min(n.image_width-1,round(cx)))
        sector=min(8,int(cx*9/n.image_width))
        n.last_target=(cx,cy,sector,s)
        n.publish_synced(cx,cy,s,sector,0.)
        n.sync_count+=1






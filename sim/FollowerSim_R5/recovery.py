"""FollowerSim R5 only. Reconfirm a continuous scan track after camera timeout."""
from collections import deque
from math import radians, hypot
from rough_fusion import ScanTrack, annotate, groups
from steering import Steering

class RecoverTrack(ScanTrack):
    def __init__(self,node):
        super().__init__(node)
        self.shadow=deque(maxlen=5)
        self.first=None
        self.deadline=None

    def expire(self):
        n=self.node
        n.gate.reset()
        self.history.clear()
        self.shadow.clear()
        self.first=self.confirm=self.deadline=None
        self.pending.clear()
        self.stats['expired']+=1

    def scan(self):
        n=self.node
        now=n.now_sec()
        if self.deadline is None:
            if not (n.gate.locked and self.history and now-n.last_camera_fix>n.lidar_max):
                return super().scan()
            self.deadline=n.last_camera_fix+n.lidar_max+1.5
            self.shadow.extend(self.history)
            self.first=None
            self.stats['hold']+=1
        # While suspended, never refresh the gate or publish from LiDAR alone.
        boxes,self.pending=self.pending,[]
        t,a,r=self.shadow[-1]
        if now>self.deadline or now-t>.21 or not n.gate.locked:
            return self.expire()
        if self.last_scan==n.scan_time or n.scan_time is None or not 0<=now-n.scan_time<=.075:
            return
        self.last_scan=n.scan_time
        possible=[(b,s) for b,s in groups(n.scan_points) if
                  abs(b-a)<=radians(9+100*(now-t)) and abs(s-r)<=.10+1.65*(now-t)]
        if len(possible)!=1 or now<self.crowded_until:
            self.first=None
            if len(possible)>1:
                self.stats['ambiguous']+=1
                self.crowded_until=self.deadline
            return
        b,s=possible[0]
        self.shadow.append((now,b,s))
        if not boxes:return
        if len(boxes)!=1:
            self.first=None
            return
        stamp,angle,cy,chroma,hist=boxes[0]
        # Match delayed images to a consistent lag on two independent frames.
        lags={round((now-u)*10) for u,q,_ in self.shadow
              if 0<=now-u<=.36 and abs(angle-q)<radians(11)}
        if not (lags and hist and n.gate.hists and chroma is not None and
                n.gate.colour_cost(chroma,hist)<=n.gate.reacquire_colour_max):
            self.first=None
            return
        first=self.first
        self.first=stamp,lags,s
        if not first or not .09<=stamp-first[0]<=.32 or not (first[1]&lags) or abs(s-first[2])>.45:
            return
        self.first=self.deadline=self.confirm=None
        self.history.clear()
        self.history.append((now,b,s))
        self.shadow.clear()
        self.need_image=False
        n.gate.bearing_rate=n.gate.range_rate=0.
        n.gate.t,n.gate.bearing,n.gate.range=now,b,s
        n.last_camera_fix,n.last_camera_bearing=stamp,b
        cx=self.functions['bearing_to_cx'](b,n.image_width,n.camera_hfov_deg)
        cx=max(0,min(n.image_width-1,round(cx)))
        sector=min(8,int(cx*9/n.image_width))
        n.last_target=(cx,cy,sector,s)
        n.publish_synced(cx,cy,s,sector,0.)
        n.sync_count+=1
        self.stats.update(['reacquired','confirmed_after_timeout','camera_back','visual'])

def attach(trial):
    tracker=RecoverTrack(trial.bus.sync)
    original=trial.advance
    def advance(detection):
        boxes,centroids=detection
        original((boxes,annotate(boxes,centroids)))
    trial.advance=advance
    return tracker

DROP=.02
LIFT=.12
def speed_cap(raw,limited,angle,rate,yaw,dist,edge):
    if raw<=limited or limited<=0:return limited
    sign=1 if angle>0 else -1
    inward=sign*(yaw if edge and yaw is not None else -rate)
    restore=min(1.,max(0.,(inward-.05)/.5))
    room=min(1.,max(0.,(dist-1.30)/.24))
    return min(raw,max(0.,limited+room*LIFT*restore-DROP*(1.-restore)))

class TurnSpeed(Steering):
    def __init__(self,bus):
        super().__init__(bus)
        self.guard=self.original
        self.original=self.cap

    def cap(self,v,w,xy,bearing,at_edge=False):
        row=self.log[-1]
        new=speed_cap(row[2],v,bearing,self.node.bearing_rate,row[1],hypot(*xy),at_edge)
        self.stats['restore']+=int(new>v)
        self.stats['trim']+=int(new<v)
        row[4]=new
        return self.guard(new,w,xy,bearing,at_edge=at_edge)

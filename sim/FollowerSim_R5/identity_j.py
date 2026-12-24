"""J: require post-occlusion camera support and consistent scan identity."""
from math import atan2
from identity_d import Continuity as D, base, Observation

def evidence(vision,path,now,start):
    # Only use images captured after search began. Align each exposure with
    # the contemporary scan, not with today's predicted track position.
    stamps=set()
    for ts,tid,sim,delta,ang,height in vision:
        if not path or tid is None or ts<start-1e-6 or not 0<=now-ts<=.85:continue
        if sim<.46 or delta>32:continue
        stamp,p=min(path,key=lambda a:abs(a[0]-ts))
        if abs(stamp-ts)>.125 or height<min(125,190/(abs(p)+.2)):continue
        if abs(atan2(p.imag,p.real)-ang)<.135:stamps.add(ts)
    return sorted(stamps)

class Continuity(D):
    def __init__(self,bus):
        super().__init__(bus)
        self.verified_at=-100.
        self.verified_key=None
        self.verifications=[]

    def match(self,now):
        mem=self.mem
        target=self.tracks.get(self.target)
        if target is None:return base.Identity.match(self,now)
        if mem.start is None and (target.last!=now or target.w<.14 or now-self.last_pub>.16):
            screen=self.blocker(now)
            if screen is not None:
                mem.begin(now,screen)
                self.stats['memory_start']+=1
        if mem.start is None:return base.Identity.match(self,now)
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
            # After prediction expiry require extra visual evidence instead
            # of silently returning an unverified old track to the publisher.
            expired=now-mem.start>9.
            if score is None:
                if not expired:continue
                score=0.
            a=atan2(tr.p.imag,tr.p.real)
            if abs(a)>.725:continue
            if any(abs(q-a)<.045 and r<abs(tr.p)-.43 for q,r in self.node.scan_points):continue
            stamps=evidence(self.vision,tr.path,now,mem.start)
            seen=len(stamps)
            needed=2 if expired or now-self.last_cam>self.node.lidar_max else 1
            if seen<needed:
                self.stats['waiting_visual']+=1
                continue
            options.append((score-.22*min(2,seen)-.12*(k==self.target),k,seen,stamps))
        options.sort()
        if options and (len(options)==1 or options[1][0]-options[0][0]>.17):
            _,key,hits,stamps=options[0]
            if mem.confirm(now,key):
                self.target=key
                self.verified_at=now
                self.verified_key=key
                self.verifications.append([round(now,3),key,mem.start,stamps,mem.count])
                if hits:self.last_cam=now
                self.stats['trajectory_return']+=1
                self.stats['visual_return']+=int(hits>0)
                self.logs.append([round(now,2),'return',key,hits])
                mem.start=None
                self.new_id=None
                return
        if now-mem.start>9.:self.stats['extended_search']+=1
        self.stats['predict']+=1
        self.logs.append([round(now,2),'search',*[ [round(x.real,3),round(x.imag,3)] for x in (mem.anchor,*mem.predicted(now))]])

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




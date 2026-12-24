"""Reproduce archived observations for diagnostic use only."""
import gzip,json,math
import monte as m, adaptive, steering, rough_fusion
def trial(i,s):
    cond=m.plan()[i-1]
    p=dict(m.b.DEFAULT,**m.CONTROL)
    for k in ('rough','noise','pace'):p[k]=cond[k]
    m.b.worker_start(s,p,True,m.SYNC)
    t=m.b.trial
    t.p=dict(t.p,delay=cond['delay'])
    t.rng=m.np.random.default_rng(cond['seed'])
    adaptive.install(t.bus)
    return t

def replay(i=64,s='loss',alt=False,trace=False):
    h=json.loads(gzip.decompress((m.b.HERE/'steer100'/f'{i:03}.json.gz').read_bytes()))
    t=trial(i,s)
    if alt:
        import recovery
        track=recovery.attach(t)
        steer=recovery.TurnSpeed(t.bus)
    else:
        track=rough_fusion.attach(t)
        steer=steering.Steering(t.bus)
    n=t.bus.sync
    if trace:
        print(n.lidar_max,n.gate.unlock_after_s)
        orig=n.on_track_timer
        def report():
            now=n.now_sec()
            boxes=[round(math.degrees(x[1]),1) for x in track.pending]
            before=track.stats.copy()
            orig()
            if 14<=now<=16.2:
                print(round(now,2),round(now-n.last_camera_fix,2),boxes,[(round(math.degrees(a),1),round(r,2)) for a,r in rough_fusion.groups(n.scan_points)],dict(track.stats-before))
        n.on_track_timer=report
    for _,boxes,centers in h['detections'][s]:
        t.advance((boxes,centers))
    if not alt:assert t.frames==h['frames'][s]
    print(dict(track.stats),sum(f[24]=='LOST' for f in t.frames[:-1])*.05)
    return t,steer
if __name__=='__main__':
    replay(trace=True)

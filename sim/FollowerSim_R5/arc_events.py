"""Planner-only replay: drive the simulation with archived identity association events.
No reference commands or ground truth are provided to the planner.
"""
from arc_run import ROOTS,OUT,r,c,m,clearance,init
import arc_run as runner
import gzip,json,sys
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch

def replay(arm,i):
    init(arm,c.plan()[i-1])
    if m.detector.model.model.predictor is None:
        import cv2,numpy as np
        m.detector.detect(cv2.imencode('.jpg',np.zeros((480,640,3),np.uint8))[1].tobytes(),0.)
    rec=runner.archive
    ref=rec['frames']['tree']
    old=rec['summary']['scores']['tree']
    t=c.tracker
    plan=t.planner
    trace=old['l_trace']
    publish=t.node.publish_synced
    def fused(cx,cy,dist,*rest):
        recorded=ref[c.t.i][38]
        assert len(recorded)==1 and cx==recorded[0][0] and abs(recorded[0][1]-dist)<1e-10
        return publish(cx,cy,recorded[0][1],*rest)
    t.node.publish_synced=fused
    # After 4 consecutive 100ms ticks without a camera update 'joint' changes
    # to 'scan_only'. For joint age <=0.31, quality() always clips to 1.
    def associate(now):
        j=round(now*10)
        stamp,state,key,byte,count=trace[j]
        assert len(t.tracks)==count,(stamp,state,len(t.tracks),count)
        t.target=key
        t.byte=byte
        t.pending=[]
        if state=='search':
            if t.mem.start is None:
                obstacle=t.blocker(now)
                assert obstacle is not None,('search',j)
                t.mem.begin(now,obstacle)
            if arm=='O':plan.stats['occluded_ticks']+=1
            return
        if t.mem.start is not None:
            if now-t.mem.start>9.:t.mem=type(t.mem)()
            else:t.mem.start=None
        if state=='joint':t.last_cam=now
        elif state=='scan_only' and trace[j-1][1]=='joint':t.last_cam=(j-4)/10
        elif state=='camera_timeout':t.last_cam=-10.
        elif state in ('covered','partial','coast'):t.last_cam=max(t.last_cam,now-t.node.lidar_max+.001)
    t.match=associate
    series=[]
    for idx,(_,boxes,pts,ids) in enumerate(rec['detections']['tree']):
        t.features=[(idx/5,key,None,box[3]-box[1]) for box,key in zip(boxes,ids)]
        c.t.advance((boxes,pts))
        for j in range(4*idx,c.t.i):
            f=c.t.frames[j]
            orig=ref[j]
            assert json.loads(m.encode(f))==orig[:36],(arm,i,j,[k for k in range(36) if orig[k]!=f[k]],f[16:18],orig[16:18])
            assert len(c.records.get(j,[]))==len(orig[38])
            for (cx,dist),(ox,od,_) in zip(c.records.get(j,[]),orig[38]):
                assert cx==ox and abs(dist-od)<1e-10,(arm,i,j,dist,od)
            if j%2:continue
            h=runner.diag.get(j//2,{})
            h.update(t=f[0],gap=f[13],state=f[24],id=orig[39],tracking=t.trace[j//2][1],
                     pose=[f[1],f[2],f[8]],target=f[9:11],guest=orig[36],tree=orig[37],clear=round(clearance(orig),6),
                     speed=f[14],cmd=f[16:18],hud=plan.hud[j//4])
            series.append(h)
    for k,val in [('plan_log',plan.log),('l_decisions',plan.decisions),('l_trace',t.trace),
                  ('l_hud',[plan.hud[j] for j in range(151)]),('plan_counts',dict(plan.stats))]:
        assert json.loads(m.encode(val))==old[k],(arm,i,k,[(key,value,old[k].get(key)) for key,value in val.items() if value!=old[k].get(key)] if k=='plan_counts' else next(((u,v) for u,v in zip(val,old[k]) if u!=v),''))
    return series

def seed(i):
    series={a:replay(a,i) for a in ROOTS}
    events=c.h.read(r.OUT/'audit.json')['tree_events'][i-1]
    summ=dict(num=i,seed=c.plan()[i-1]['seed'],events=events,source='association events',
              count={a:sum(len(x.get('opts',[])) for x in series[a]) for a in ROOTS},matched=None)
    path=OUT/f'{i:03}.json.gz'
    if path.exists():
        assert json.loads(m.encode(series))==json.loads(gzip.decompress(path.read_bytes()))['series']
    else:m.atomic(path,gzip.compress(m.encode(dict(summary=summ,series=series)),compresslevel=2))
    print('Verified events',i,summ['count'],flush=True)
if __name__=='__main__':
    for i in map(int,sys.argv[1:]):seed(i)


"""Paired comparison using original commands, detections and controller traces."""
import time,sys,statistics
import s_study as lab
from s_distance import measure
from s_study import OUT,m,c,ARMS
def at_diff(a,b,key):
    return next((j for j,(x,y) in enumerate(zip(a,b,strict=True)) if key(x,y)),None)
def compare(ref,rec):
    x,y=[v['frames']['tree'] for v in (ref,rec)]
    u,v=[z['detections']['tree'] for z in (ref,rec)]
    j=at_diff(x,y,lambda a,b:any(abs(t-w)>1e-6 for t,w in zip(a[16:18],b[16:18])))
    img=at_diff(u,v,lambda a,b:a[0]!=b[0])
    box=at_diff(u,v,lambda a,b:a[1:3]!=b[1:3])
    switches=at_diff(x,y,lambda a,b:a[39]!=b[39])
    z=ref['summary']['scores']['tree']
    p=z['q_info'].get(str(j//2),{}) if j!=None else {}
    def first(i,hz):return None if i==None else i/hz
    return dict(command=first(j,20),jpeg=first(img,5),boxes=first(box,5),identity=first(switches,20),
        prior_image_diff=img!=None and (j==None or 4*img<=j),prior_box_diff=box!=None and (j==None or 4*box<=j),
        camera_on=bool(p.get('camera')),adaptive_on=bool(p.get('adapt')),
        S_cmd=x[j][16:18] if j!=None else None,arm_cmd=y[j][16:18] if j!=None else None)
def process(i):
    block=lab.raw(i)
    ref=lab.full.raw(i)
    assert ref['summary']['condition']==block['metrics']['condition']
    recs={'S':ref,'B':lab.reference('B',i),**block['records']}
    return dict(round=i,seed=ref['summary']['condition']['seed'],
        differences={k:compare(ref,recs[k]) for k in ARMS},
        distances={k:measure(v) for k,v in recs.items()})
def summarize(rows):
    stats={}
    for a in ARMS:
        rr=[r['differences'][a] for r in rows]
        stats[a]=dict(changed=[i+1 for i,t in enumerate(rr) if t['command']!=None],
            changed_id=[i+1 for i,t in enumerate(rr) if t['identity']!=None],
            **{k:[i+1 for i,t in enumerate(rr) if t[k]] for k in ('prior_image_diff','prior_box_diff','camera_on','adaptive_on')})
    common=[r['distances'] for r in rows if all(v['past'] for v in r['distances'].values())]
    matched=[r for r in common if all(v['delay_s']!=None for v in r.values())]
    return dict(changes=stats,all_past=len(common),all_regained=len(matched),
        matched={a:dict(gap_at_cross=statistics.median(r[a]['gap_at_cross'] for r in matched),
                        delay=statistics.median(r[a]['delay_s'] for r in matched),
                        far_after=sum(r[a]['after'] for r in matched)) for a in lab.ALL} if matched else {})
if __name__=='__main__':
    rows=[]
    for i in range(1,101):
        while not (OUT/f'{i:03}.json.gz').exists():
            if '--follow' not in sys.argv:sys.exit()
            time.sleep(10)
        rows.append(process(i))
        m.atomic(OUT/'commands.json',m.encode(dict(summary=summarize(rows),rows=rows)))
        if i%10==0:print('commands',i,flush=True)
    assert len({r['seed'] for r in rows})==100

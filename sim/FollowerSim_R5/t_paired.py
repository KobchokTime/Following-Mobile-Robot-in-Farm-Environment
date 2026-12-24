"""Paired analysis of T and the two frozen archive arms."""
import sys,time,json,statistics as st
import numpy as np
import t_run as lab
from s_distance import measure
from t_run import OUT,m,c

def changes(old,new):
    x,y=[z['frames']['tree'] for z in (old,new)]
    u,v=[z['detections']['tree'] for z in (old,new)]
    first=next((j for j,(f,g) in enumerate(zip(x,y,strict=True)) if f[16:18]!=g[16:18]),None)
    equal=[k for k in range(151) if first is None or k*4<=first]
    mismatches=[k for k in equal if u[k][0]!=v[k][0]]
    different=[k for k in equal if u[k][1:3]!=v[k][1:3]]
    return dict(first_command_s=None if first is None else first/20,
        initial_frames=len(equal),different_image=mismatches,different_boxes=different)
def sample(i):
    data={a:lab.reference(a,i) for a in 'IC'}
    data['T']=lab.raw(i)
    assert all(rec['summary']['condition']==c.plan()[i-1] for rec in data.values())
    z=data['T']['summary']['scores']['tree']
    eta=[v['ttc'] for v in z['q_info'].values() if v.get('ttc') is not None]
    return dict(round=i,seed=c.plan()[i-1]['seed'],dist={a:measure(x) for a,x in data.items()},
        compare={a:changes(data[a],data['T']) for a in 'IC'},timed=len(eta),
        active_boost=sum(x.get('added',0)>1e-6 for x in z['q_info'].values()))
def analyze(rows):
    stats=c.h.read(OUT/'summary.json')[:len(rows)]
    common=[row['dist'] for row in rows if all(z['past'] for z in row['dist'].values())]
    regained=[row for row in common if all(z['delay_s']!=None for z in row.values())]
    n=len(stats)
    draws=np.random.default_rng(93810).integers(0,n,size=(10000,n))
    report=dict(n=n,all_past=len(common),all_regain=len(regained),duration_arms={},pairs={},
        timed_rounds=sum(x['timed']>0 for x in rows),timed_ticks=sum(x['timed'] for x in rows))
    for a in 'ICT':
        if regained:
            report['duration_arms'][a]=dict(
                at_cross_m=st.median(row[a]['gap_at_cross'] for row in regained),
                delay_s=st.median(row[a]['delay_s'] for row in regained),
                before=sum(row[a]['far']-row[a]['after'] for row in regained),
                after=sum(row[a]['after'] for row in regained))
    for a in 'IC':
        pair=report['pairs'][a]=dict(
            command_changed=[r['round'] for r in rows if r['compare'][a]['first_command_s']!=None],
            prior_image_diff=[r['round'] for r in rows if r['compare'][a]['different_image']],
            prior_box_diff=[r['round'] for r in rows if r['compare'][a]['different_boxes']])
        for k in ['past','passed','stalled','wrong','coverage','rmse','correct_pct','lost_s','wrong_s']:
            d=np.array([float(row['scores']['tree'][k])-float(row['base'][a]['tree'][k]) for row in stats])
            pair[k]=dict(delta=d.mean().item(),ci95=np.percentile(d[draws].mean(axis=1),[2.5,97.5]).tolist(),
                higher=(np.flatnonzero(d>0)+1).tolist(),lower=(np.flatnonzero(d<0)+1).tolist())
    return report
if __name__=='__main__':
    rows=[]
    for i in range(1,101):
        while len(c.h.read(OUT/'summary.json'))<i:
            if '--follow' not in sys.argv:sys.exit()
            time.sleep(5)
        rows.append(sample(i))
        if i%10==0 or i==1:
            m.atomic(OUT/'paired.json',m.encode(dict(summary=analyze(rows),rows=rows)))
            print('paired',i,flush=True)
    assert len(set(x['seed'] for x in rows))==100

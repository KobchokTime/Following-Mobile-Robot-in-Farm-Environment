"""Check P, N and O independently from their original gzip records, then pair by seed."""
from collections import Counter
import math,csv,base64,gzip,json,sys,statistics
import l_study_audit as study
import trail_run as r
import crowd_audit as old
import crowd_events as events
from trail_run import m,c,OUT
def stats(rows):
    report=old.stats(rows)
    for s,item in report.items():
        pair=[(a['scores'][key],b['scores'][key]) for a,b in zip(r.prior,rows) for key in c.SCENES if s in ('all',key)]
        item.update(gain=sum(y['passed'] and not x['passed'] for x,y in pair),
                    regression=sum(x['passed'] and not y['passed'] for x,y in pair),
                    wrong_new=sum(y['wrong'] and not x['wrong'] for x,y in pair),
                    id_pass=sum(y['final']=='T' and not y['wrong'] and y['correct_pct']>=85 for x,y in pair),
                    id_old=sum(x['final']=='T' and not x['wrong'] and x['correct_pct']>=85 for x,y in pair),
                    reacquired=sum(y['tracking'].get('reacquired',0)>0 for x,y in pair))
    return report
def after_tree(fs):
    timing=events.describe(fs)
    trunk=timing['trunk']
    if trunk is None:return timing
    # First sustained return after the start of a loss spanning the trunk.
    gap=next((j for j,f in enumerate(fs) if f[0]>=trunk and f[39]!='T'),None)
    timing['sustained']=next((fs[j][0] for j in range(gap,582) if all(f[39]=='T' for f in fs[j:j+20])),None) if gap is not None else None
    return timing
def clearance(f):
    x,y,r=f[37]
    u=x-f[1];v=y-f[2];ca=math.cos(f[8]);sa=math.sin(f[8])
    return math.hypot(max(0,abs(u*ca+v*sa)-.25),max(0,abs(v*ca-u*sa)-.24))-r
def check(i,row):
    pair=[];evt={}
    for arm,root,plain,label in [('P',r.prev.prev.OUT,r.ref[i-1],'l_trace'),('N',r.matched.OUT,r.prior[i-1],'l_trace'),('O',OUT,row,'l_trace')]:
        rec=r.raw(root,i)
        full=rec['summary']
        fresh=study.check(i,full,rec)
        if arm=='O':digest=m.digest(OUT/f'{i:03}.json.gz')
        for scene,measures in r.prev.prev.summary(rec).items():
            assert measures=={k:plain['scores'][scene][k] for k in measures}
        stem='l'
        if arm=='P':assert all(z['enabled']=='P' for z in full['scores'].values())
        for s,z in full['scores'].items():
            trace=z.pop(label)
            assert len(trace)==301 and all(v[0]==j/10 for j,v in enumerate(trace))
            assert sum(v[1] in ('joint','scan_only') for v in trace)==z['fused']
            assert z['tracking']['images']==151
            assert all(len(ids)==len(boxes) for _,boxes,_,ids in rec['detections'][s])
            plan=z.pop('plan_log',[])
            modes={q[0]:q[1] for q in plan}
            fs=rec['frames'][s]
            hold=sum(q[24]=='HOLD' for q in fs[:-1])/20
            far=sum(q[24]=='HOLD' and q[13]>1.500000001 for q in fs[:-1])/20
            assert z['hold_s']==hold and z['far_hold_s']==far
            decisions=z.pop(stem+'_decisions')
            assert len(decisions)==sum(k!='catch' for k in modes.values())
            for j,(t,action,spare) in enumerate(decisions):
                if action in ('go','release'):
                    assert modes[t]=='bypass' and spare>=0.
                    if action=='release':
                        t0,prev,h=decisions[j-1]
                        assert j>0 and prev=='confirm' and abs(t-t0-.1)<1e-6 and spare>=.01 and h>=.01
                else:assert modes[t]=='hold'
            assert sum(v[1]=='release' for v in decisions)==z['plan_counts'].get('releases',0)
            if arm in ('P','N','O'):
                counts=z['plan_counts']
                assert counts['grid_scans']==301
                hud=z.pop(stem+'_hud')
                assert len(hud)==151
                actions={q[0]:q[1] for q in decisions}
                for j,h in enumerate(hud):
                    assert len(base64.b64decode(h['cells'],validate=True))==400
                    assert h['mode'] in ('SCAN','FOLLOW','BYPASS','REPLAN','EXIT','SEARCH','CATCH','PRE-GAP','PREVIEW')
                    assert h.get('gate')==actions.get(j/5)
                    if 'path' in h:
                        assert h['mode'] in ('BYPASS','REPLAN','PREVIEW','PRE-GAP')
                        assert len(h['path'])==len(h['alt'])==2 and 'obstacle' in h
                    if h.get('gate') in ('blocked','confirm'):assert h['cmd']==[0.,0.]
                assert counts.get('replan_go',0)<=counts.get('replan_ticks',0)
                if arm=='O':
                    assert counts.get('optimized_ticks',0)==len(decisions)
                    assert counts.get('selected_arc',0)==counts.get('bypass_ticks',0)
                    assert counts.get('breadcrumb',0)<=counts.get('path_memory',0)
                    assert all(h['mode']!='SEARCH' or ('goal' in h and 'cmd' not in h) for h in hud)
                    assert all(len(h['curve'])==11 and h['gate'] in ('go','release') for h in hud if 'curve' in h)
                    assert all(len(h['crumb'])==2 and h['crumb'][0]>=0 for h in hud if 'crumb' in h)
                    assert all(not counts.get(k,0) for k in ('pre_ticks','early_lock','curve_ticks'))
                if arm=='N':
                    assert not counts.get('visibility_ticks',0)
                    assert counts.get('curve_ticks',0)==len(decisions)
                    assert counts.get('pre_boost',0)<=counts.get('pre_ticks',0)
                    assert counts.get('preview_ticks',0)<=counts.get('plan',0)
                    assert all(h.get('gap_set')==1.09 for h in hud if h['mode']=='PRE-GAP')
                    assert all(len(h['curve'])==12 for h in hud if 'curve' in h)
                    assert all(.60<=h['radius']<=.90 for h in hud if 'radius' in h)
                    assert all(h['mode']!='SEARCH' or ('goal' in h and 'cmd' not in h) for h in hud)
                    assert all(len(h.get('trail',[]))<=16 for h in hud)
            if s=='tree':decisions_tree=decisions
            assert all(abs(v)<=.85001 and abs(w)<=.80001 and (mode!='bypass' or g>=.08299) for _,mode,_,v,w,g in plan)
            assert all(v==w==0 for _,mode,_,v,w,g in plan if mode=='hold')
            if arm in ('P','N','O'):
                assert len(plan)==len(modes)
                for key in ('catch','bypass','hold'):
                    assert sum(v[1]==key for v in plan)==z['plan_counts'].get(key+'_ticks',0)
            if arm in ('P','N','O'):
                logs=z.pop(stem+'_events')
                assert sum(v[1]=='return' for v in logs)==z['tracking'].get('trajectory_return',0)
                assert sum(v[1]=='search' for v in trace)==z['tracking'].get('search',0)
            for j,f in enumerate(fresh[s]):
                f.extend([trace[j//2][1],modes.get((j//2)/10,'')])
                if arm in ('P','N','O') and j%4==0:f.append(hud[j//4])
                if f[15]=='search':assert not f[13]
        if arm=='O':assert full==plain
        pair.append(fresh)
        evt[arm]=after_tree(rec['frames']['tree'])
        gap,stamp=min((clearance(f),f[0]) for f in rec['frames']['tree'])
        evt[arm].update(min_trunk_m=gap,closest_at=stamp)
        fs=rec['frames']['tree']
        acts={q[0]:q[1] for q in decisions_tree}
        peak=run=near=0
        for j,f in enumerate(fs[:-1]):
            stopped=f[13]>1.5 and f[24]=='HOLD' and clearance(f)<=.30 and acts.get((j//2)/10)=='blocked'
            run=run+1 if stopped else 0
            peak=max(peak,run)
            near+=int(stopped)
        evt[arm].update(near_hold=near/20,stalled=peak>=20,peak_s=peak/20,past=fs[-1][1]>fs[0][37][0]+.55)
        trunk=evt[arm]['trunk']
        if trunk is not None and trunk>=1.:
            before=fs[round(trunk*20)-20:round(trunk*20)]
            evt[arm].update(pre_gap=statistics.mean(f[13] for f in before),
                            pre_below=sum(f[13]<.899999999 for f in before),
                            pre_above=sum(f[13]>1.500000001 for f in before))
        if evt[arm]['past']:
            j=next(ix for ix,f in enumerate(fs) if f[1]>f[37][0]+.55)
            outside=sum(not .899999999<=f[13]<=1.500000001 for f in fs[:j])
            evt[arm].update(exit_gap=fs[j][13],exit_time=fs[j][0],outside_before_exit=outside,
                beyond_budget=outside>90)
        if arm=='N':control=rec['detections']
        if arm=='P':ref=rec
        else:
            for s in c.SCENES:
                assert ref['frames'][s][0][35]==rec['frames'][s][0][35]
                assert ref['detections'][s][0]==rec['detections'][s][0]
                if arm=='O' and s in ('cross','twin'):
                    assert [d[0] for d in rec['detections'][s]]==[d[0] for d in control[s]]
                for left,right in zip(pair[0][s],fresh[s]):
                    assert left[0]==right[0] and left[8:13]==right[8:13]
    return pair,digest,evt
def offline(rows,frames):
    payload=dict(history=[r.light(z) for z in rows],P=[r.light(z) for z in r.ref],N=[r.light(z) for z in r.prior],
        plan=c.plan(),frames=frames,csv=base64.b64encode((OUT/'results.csv').read_bytes()).decode())
    html=(r.HERE/'trail.html').read_text(encoding='utf-8')
    js=(r.HERE/'trail.js').read_text(encoding='utf-8')
    html=html.replace('<script type="module" src="./trail.js"></script>','<script>window.RECORD='+m.encode(payload).decode()+'</script><script type="module">'+js+'</script>')
    m.atomic(OUT/'review.html',html.encode())
def main():
    rows=c.h.read(OUT/'summary.json')
    assert len(set(q['condition']['seed'] for q in rows))==len(rows)
    assert all(q['condition']==r.ref[i]['condition']==r.prior[i]['condition']==c.plan()[i] for i,q in enumerate(rows))
    st=stats(rows)
    print(json.dumps(st,indent=1),flush=True)
    if '--stats' in sys.argv:return
    assert c.h.read(OUT/'manifest.json')==r.protocol()
    hashes={};frames=[];trees=[]
    for i,row in enumerate(rows,1):
        a,hashes[i],ev=check(i,row)
        frames.append(a);trees.append(ev)
    print('verified rounds',len(rows))
    if len(rows)!=100:return
    with (OUT/'results.csv').open(encoding='utf-8-sig',newline='') as f:table=list(csv.DictReader(f))
    assert len(table)==300
    for j,line in enumerate(table):
        i=j//3;s=c.SCENES[j%3]
        assert line['scene']==s
        assert all(line[k]==str(v) for k,v in rows[i]['condition'].items())
        for tag,arm in [('P',r.ref),('N',r.prior),('O',rows)]:
            z=arm[i]['scores'][s]
            assert all(line[tag+'_'+k]==('' if z[k] is None else str(z[k])) for k in c.FIELDS+['hold_s','far_hold_s','past','stalled','peak_s','min_gap_m'])
            assert line[tag+'_reasons']=='+'.join(z['reasons'])
    np=m.np
    delta=np.array([y['passed']-x['passed'] for x,y in zip(r.prior,rows)])
    ci=np.percentile(np.random.default_rng(1402).choice(delta,(10000,100)).mean(axis=1)*100/3,[2.5,97.5])
    calls=sum((Counter(z['tracking']) for row in rows for z in row['scores'].values()),Counter())
    res=dict(rounds=100,trials_per_arm=300,hashes=hashes,P=old.stats(r.ref),N=old.stats(r.prior),O=st,comparison='O vs N',
       tracking=calls,planner={s:sum((Counter(row['scores'][s]['plan_counts']) for row in rows),Counter()) for s in c.SCENES},paired_pass_pp_95=ci.tolist(),tree_events=trees,
       files={k:m.digest(OUT/k) for k in ('summary.json','manifest.json','results.csv')})
    res['tree_distances']={}
    for tag,k in [('P',0),('N',1),('O',2)]:
        series=[q[k]['tree'] for q in frames]
        far=[f for a in series for f in a if f[1]>1.500000001]
        coverage=[sum(.899999999<=f[1]<=1.500000001 for f in a) for a in series]
        res['tree_distances'][tag]=dict(too_far=len(far),far_correct=sum(f[3]=='T' for f in far),
            too_close=sum(f[1]<.899999999 for a in series for f in a),in_band=coverage,
            median_pct=statistics.median(coverage)/601*100,
            closest=min((ev[tag]['min_trunk_m'],i,ev[tag]['closest_at']) for i,ev in enumerate(trees,1)))
    rng=np.random.default_rng(1414)
    draw=rng.integers(0,100,(10000,100))
    res['paired_tree']={}
    for tag,base in [('P',r.ref),('N',r.prior)]:
        data={}
        res['paired_tree']['O-'+tag]=data
        delta=np.array([y['passed']-x['passed'] for x,y in zip(base,rows)])
        data['overall_pp_95']=np.percentile(delta[draw].mean(axis=1)*100/3,[2.5,97.5]).tolist()
        for key in ['hold_s','far_hold_s','lost_s','coverage','rmse','overlap','passed','wrong_s','switches','stalled','past','peak_s']:
            x,y=[np.array([q['scores']['tree'][key] for q in a],float) for a in (base,rows)]
            d=y-x
            data[key]=dict(base_sum=float(x.sum()),O_sum=float(y.sum()),mean_delta=float(d.mean()),
                lower=int((d<0).sum()),equal=int((d==0).sum()),higher=int((d>0).sum()),
                ci95=np.percentile(d[draw].mean(axis=1),[2.5,97.5]).tolist())
    print('paired bootstrap CI',ci,'tracking',calls)
    with (OUT/'tree_phases.csv').open('w',encoding='utf-8-sig',newline='') as auditfile:
        fields=['round','seed','arm','trunk','pre_gap','pre_below','pre_above','past','exit_gap','exit_time','outside_before_exit','beyond_budget','stalled','peak_s','min_trunk_m','closest_at']
        writer=csv.DictWriter(auditfile,fieldnames=fields,extrasaction='ignore')
        writer.writeheader()
        for i,tree in enumerate(trees):
            for tag in 'PNO':writer.writerow(dict(tree[tag],round=i+1,seed=rows[i]['condition']['seed'],arm=tag))
    res['files']['tree_phases.csv']=m.digest(OUT/'tree_phases.csv')
    m.atomic(OUT/'audit.json',m.encode(res))
    offline(rows,frames)
if __name__=='__main__':main()








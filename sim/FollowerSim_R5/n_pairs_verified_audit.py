"""Recompute scores from every raw frame, then estimate paired effects by seed."""
import gzip,json,math,csv,statistics,base64,sys
from collections import Counter
import n_pairs_verified as lab
from n_pairs_verified import m,c,ALL,ARMS,HERE,OUT
from memory_audit import clearance

from l_study_audit import check
from crowd_events import describe

def summarize(rows):
    res={}
    rng=m.np.random.default_rng(12483)
    n=len(rows)
    draws=rng.integers(n,size=(10000,n))
    def paired(x):
        d=m.np.asarray(x)
        return dict(mean=float(d.mean()),ci95=m.np.percentile(d[draws].mean(axis=1),[2.5,97.5]).tolist(),
                    lower=int((d<0).sum()),higher=int((d>0).sum()),ties=int((d==0).sum()))
    for arm in ALL:
        part=res[arm]={}
        for s in [*lab.SC,'all']:
            scenes=lab.SC if s=='all' else [s]
            zs=[r[arm][k] for r in rows for k in scenes]
            total={k:round(sum(z[k] for z in zs),5) for k in 'passed switches wrong wrong_s contact overlap lost_s hold_s far_hold_s'.split()}
            total.update(n=len(zs),median_rmse=statistics.median(z['rmse'] for z in zs),median_coverage=statistics.median(z['coverage'] for z in zs),
                id_pass=sum(z['final']=='T' and not z['wrong'] and z['correct_pct']>=85 for z in zs),end_target=sum(z['final']=='T' for z in zs),
                reasons=Counter(y for z in zs for y in z['reasons']))
            if arm!='P':
                total['changes']=[(i,k,r[arm][k]['passed']) for i,r in enumerate(rows,1) for k in scenes if r[arm][k]['passed']!=r['P'][k]['passed']]
                total['paired']={key:paired([sum(r[arm][k][key]-r['P'][k][key] for k in scenes)/len(scenes) for r in rows])
                                for key in ['passed','lost_s','far_hold_s','hold_s','overlap','coverage','rmse']}
            part[s]=total
    res['comparisons']={}
    # Pair within a seed, then bootstrap over independent seeds. Positive means
    # more of the named outcome in the left arm; HOLD/LOST are seconds per trial.
    for a,b in [(a,b) for a in ARMS for b in ('P','N')]+[('N','P')]:
        res['comparisons'][a+'-'+b]={k:paired([r[a]['tree'][k]-r[b]['tree'][k] for r in rows]) for k in
            ('stalled','past','coverage','rmse','lost_s','far_hold_s','overlap','passed','switches')}
    for a in ALL:
        res[a]['tree'].update({k:sum(r[a]['tree'][k] for r in rows) for k in ('stalled','past')})
    # Within-seed differences of differences. Both levels of the third
    # feature are reported separately to reveal conditional interactions.
    res['interactions']={}
    def label(features):
        return {frozenset('' if a=='P' else 'AGC' if a=='N' else a):a for a in ALL}[frozenset(features)]
    for pair in ARMS:
        third=next(f for f in 'AGC' if f not in pair)
        for rest in ('',third):
            both,left,right,base=[label(f+rest) for f in (pair,pair[0],pair[1],'')]
            key=pair+'_'+(rest or 'P')
            res['interactions'][key]={k:paired([float(r[both]['tree'][k])-r[left]['tree'][k]-r[right]['tree'][k]+r[base]['tree'][k] for r in rows]) for k in ('stalled','past','coverage','rmse','lost_s','far_hold_s')}
    return res

def verify(i,row):
    pack=lab.read(OUT,i)
    assert pack['condition']==c.plan()[i-1] and pack['metrics']==row
    records={'P':lab.baseline(i),**pack['records'],**lab.older(i),'N':lab.read(lab.ref.OUT,i)}
    frames={};events={}
    assert tuple(records)==ALL
    for a,rec in records.items():
        full=rec['summary']
        assert lab.summary(rec)==row[a]
        assert full['passed']==sum(z['passed'] for z in full['scores'].values())
        fresh=check(i,full,rec)
        for s,z in full['scores'].items():
            tag='l'
            trace=z[tag+'_trace'];log=z['plan_log']
            assert len(trace)==301 and all(v[0]==j/10 for j,v in enumerate(trace))
            assert sum(v[1] in ('joint','scan_only') for v in trace)==z['fused']
            assert z['tracking']['images']==151
            assert all(len(ids)==len(boxes) for _,boxes,_,ids in rec['detections'][s])
            assert all(abs(v)<=.85001 and abs(w)<=.80001 and (mode!='bypass' or g>=.08299) for _,mode,_,v,w,g in log)
            assert all(v==w==0 for _,mode,_,v,w,g in log if mode=='hold')
            modes={q[0]:q[1] for q in log}
            assert len(modes)==len(log)
            counts=z['plan_counts']
            for k in ('hold','bypass','catch'):assert counts.get(k+'_ticks',0)==sum(q[1]==k for q in log)
            decisions=z[tag+'_decisions']
            assert len(decisions)==sum(mode!='catch' for mode in modes.values())
            actions={d[0]:d[1] for d in decisions}
            for ix,(time,action,slack) in enumerate(decisions):
                if action in ('go','release'):
                    assert slack>=0 and modes[time]=='bypass'
                    if action=='release':
                        prev,act,val=decisions[ix-1]
                        assert ix>0 and act=='confirm' and min(slack,val)>=.01 and abs(time-prev-.1)<1e-6
                else:assert modes[time]=='hold'
            if a!='N':assert z['enabled']==a
            assert counts.get('visibility_ticks',0)==0
            assert counts.get('curve_ticks',0)==(len(decisions) if ('C' in a or a=='N') else 0)
            if 'A' not in a and a!='N':assert counts.get('early_lock',0)==counts.get('preview_ticks',0)==0
            if 'G' not in a and a!='N':assert counts.get('pre_ticks',0)==counts.get('pre_boost',0)==0
            assert counts.get('pre_boost',0)<=counts.get('pre_ticks',0)
            assert counts.get('preview_ticks',0)<=counts.get('plan',0)
            if a in ALL:
                hud=z['l_hud']
                assert len(hud)==151 and counts['grid_scans']==301
                for tick,h in enumerate(hud):
                    assert len(base64.b64decode(h['cells'],validate=True))==400
                    assert h.get('gate')==actions.get(tick/5)
                    if h['mode']=='PRE-GAP':assert ('G' in a or a=='N') and h['gap_set']==1.09
                    if 'curve' in h:assert ('A' in a or a=='N') and len(h['curve'])==12
                    if 'kappa' in h:assert ('C' in a or a=='N')
                    if h['mode']=='SEARCH':assert 'cmd' not in h
                    if h.get('gate') in ('blocked','confirm'):assert h['cmd']==[0.,0.]
            assert len([p for p in z[tag+'_events'] if p[1]=='return'])==z['tracking'].get('trajectory_return',0)
            if s=='tree':
                phase=peak=0
                fs=rec['frames'][s]
                for ix,q in enumerate(fs[:-1]):
                    if q[24]=='HOLD' and q[13]>1.5 and clearance(q)<=.30 and actions.get(ix//2/10)=='blocked':phase+=1
                    else:phase=0
                    peak=max(phase,peak)
                t=row[a][s]
                assert t['past']==(fs[-1][1]>fs[0][37][0]+.55) and t['stalled']==(peak>=20)
                assert t['min_gap_m']==min(map(clearance,fs))
            for j,f in enumerate(fresh[s]):
                f.extend([trace[j//2][1],modes.get((j//2)/10,'')])
                if j%4==0:f.append(hud[j//4])
                if f[15]=='search':assert not f[13]
            assert rec['frames'][s][0][35]==records['P']['frames'][s][0][35]
            assert rec['detections'][s][0]==records['P']['detections'][s][0]
            if a in ARMS and s in ('cross','twin'):
                assert [x[0] for x in rec['detections'][s]]==[x[0] for x in records['N']['detections'][s]]
            if a!='P':assert all(f[8:13]==b[8:13] for f,b in zip(fresh[s],frames['P'][s]))
        fs=rec['frames']['tree']
        t=row[a]['tree']
        trunk=describe(fs)['trunk']
        pre=round(trunk*20) if trunk is not None else 0
        exit_i=next((j for j,f in enumerate(fs) if f[1]>f[37][0]+.55),None) if t['past'] else None
        outside=sum(not .899999999<=f[13]<=1.500000001 for f in fs[:exit_i])
        counts=full['scores']['tree']['plan_counts']
        events[a]=dict(round=i,seed=pack['condition']['seed'],arm=a,trunk=trunk,
            pre_gap=statistics.mean(f[13] for f in fs[pre-20:pre]) if pre>=20 else None,
            exit_gap=fs[exit_i][13] if exit_i is not None else None,
            exit_time=fs[exit_i][0] if exit_i is not None else None,
            outside_before_exit=outside if exit_i is not None else None,
            beyond_budget=outside>90 if exit_i is not None else None,
            **{k:t[k] for k in ('passed','past','stalled','peak_s','min_gap_m','coverage','rmse','lost_s','far_hold_s','final')},
            **{k:counts.get(k,0) for k in ('path_memory','early_lock','preview_ticks','pre_ticks','pre_boost','curve_ticks')})
        assert fresh==lab.compact(rec)
        frames[a]=fresh
    return frames,events

def main():
    rows=c.h.read(OUT/'summary.json')
    assert c.h.read(OUT/'manifest.json')==lab.protocol()
    assert len({z['seed'] for z in c.plan()})==100
    events=[];hashes={};frames=[]
    for i,row in enumerate(rows,1):
        f,e=verify(i,row)
        hashes[i]=m.digest(OUT/f'{i:03}.json.gz')
        frames.append(base64.b64encode(gzip.compress(m.encode(f),compresslevel=2,mtime=0)).decode())
        events.append(e)
        if i%20==0:print('verified',i,flush=True)
    print('rounds',len(rows),flush=True)
    if len(rows)!=100:return
    assert (OUT/'results.csv').read_bytes()==lab.table(rows)
    with (OUT/'results.csv').open(encoding='utf-8-sig',newline='') as f:lines=list(csv.DictReader(f))
    assert len(lines)==300
    for i,line in enumerate(lines):
        j=i//3;s=lab.SC[i%3]
        assert line['scene']==s and int(line['seed'])==c.plan()[j]['seed']
        for a in ALL:
            for k,v in rows[j][a][s].items():
                assert line[a+'_'+k]==('+'.join(v) if k=='reasons' else '' if v is None else str(v))
    res=summarize(rows)
    with (OUT/'tree_phases.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(events[0]['P']))
        w.writeheader()
        for event in events:
            for a in ALL:w.writerow(event[a])
    with (OUT/'interactions.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['pair','base','tree_metric','mean_difference_of_differences','lo95','hi95','lower','ties','higher'])
        for key,values in res['interactions'].items():
            for metric,stats in values.items():
                w.writerow([*key.split('_'),metric,stats['mean'],*stats['ci95'],stats['lower'],stats['ties'],stats['higher']])
    report=dict(summary=res,hashes=hashes,tree_phases=events,references=[lab.PROOT.name,lab.ref.OUT.name,lab.single.OUT.name],
                files={k:m.digest(OUT/k) for k in ('manifest.json','summary.json','results.csv','tree_phases.csv','interactions.csv')})
    m.atomic(OUT/'audit.json',m.encode(report))
    payload=dict(history=rows,frames=frames,plan=c.plan(),csv=base64.b64encode((OUT/'results.csv').read_bytes()).decode())
    html=(HERE/'n_pairs_verified.html').read_text(encoding='utf-8')
    js=(HERE/'n_pairs_verified.js').read_text(encoding='utf-8')
    html=html.replace('<script type="module" src="./n_pairs_verified.js"></script>','<script>window.RECORD='+m.encode(payload).decode()+'</script><script type="module">'+js+'</script>')
    m.atomic(OUT/'review.html',html.encode())
    print('verified 2400 cases / 300 CSV rows and created replay')
if __name__=='__main__':main()







"""Recalculate each ablation trial from raw data. Stream verified replays while the experiment runs."""
import time,sys,json,base64,gzip,csv,statistics as st,io
from collections import Counter
import numpy as np
import l_study_audit
import s_study as lab
from s_study import OUT,HERE,m,c,scenes,r,ARMS,ALL,FEATURES
from s_distance import measure

def check(i,rec,arm,metrics,refs):
    full=rec['summary']
    assert full['condition']==metrics['condition']==c.plan()[i-1]
    assert lab.full.short(full)['scores']==metrics['models'][arm]
    assert sum(z['passed'] for z in full['scores'].values())==full['passed']
    l_study_audit.check(i,full,rec)
    metric=r.prev.prev.summary(rec)
    for a,previous in refs.items():
        assert previous['summary']['condition']==metrics['condition']
        assert lab.full.short(previous['summary'])['scores']==metrics['models'][a]
        for s in scenes:
            assert previous['frames'][s][0][35]==rec['frames'][s][0][35]
            old=previous['detections'][s];new=rec['detections'][s]
            assert old[0][:3]==new[0][:3],(arm,i,s,'first')
            if s!='tree':
                assert all(u[:3]==v[:3] for u,v in zip(old,new,strict=True)),(arm,i,s,'camera')
                assert previous['frames'][s]==rec['frames'][s],(arm,i,s,'control trajectory')
    for s,z in full['scores'].items():
        fs=rec['frames'][s]
        assert all(z[k]==v for k,v in metric[s].items())
        assert len(z['l_trace'])==301 and len(z['l_hud'])==z['tracking']['images']==151
        assert all(len(d[1])==len(d[3]) for d in rec['detections'][s])
        assert z['fused']==sum(x[1] in ('joint','scan_only') for x in z['l_trace'])
        counts=z['plan_counts']
        assert z['omitted']==FEATURES[arm] and not counts.get(FEATURES[arm]+'_ticks')
        assert not counts.get('lead_ticks')
        if arm=='O':assert not counts.get('occlusion_return') and not any(h.get('hidden') for h in z['l_hud'])
        if arm=='G':assert not counts.get('adaptive_boost')
        if s!='tree':assert not any(counts.get(k+'_ticks') for k in FEATURES.values())
        dec=z['l_decisions']
        profiles=z['q_info']
        assert sum(q['catch'] for q in profiles.values())==counts.get('post_catch',0)
        assert sum(q['exit'] for q in profiles.values())==counts.get('exit_ticks',0)
        if s!='tree':assert not any(counts.get(k,0) for k in ('exit_ticks','post_catch','momentum_ticks'))
        for key in ('early','lead','curve'):
            assert sum(bool(v.get(key)) for v in profiles.values())==counts.get(key+'_ticks',0)
        assert sum(bool(x.get('camera')) for x in profiles.values())==counts.get('visibility_ticks',0)
        assert sum(bool(x.get('adapt')) for x in profiles.values())==counts.get('adaptive_ticks',0)
        assert sum(x.get('added',0)>1e-6 for x in profiles.values())==counts.get('adaptive_boost',0)
        for tick,prof in profiles.items():
            if prof.get('camera'):
                opts=z['p_diag'][tick]['opts']
                assert sum(o[10]>.6000001 for o in opts)<=prof['outside']<=sum(o[10]>.5999999 for o in opts)
            if prof.get('adapt'):assert prof['added']>=0 and prof['debt']>.05999
            if prof.get('early'):assert prof['entry'][0]>=2.55
            if prof.get('lead'):assert .48<=prof['horizon']<=1.65 and len(prof['intercept'])==2
            if prof.get('curve'):assert 0<=prof['smooth']<=.85001 and abs(prof['preview'])<=.80001
            assert prof['lag']>=.2-1e-9 and 0<prof['decel']<=1.00001
            if prof['exit']:assert len(prof['route'])==2
            if tick in z['p_diag']:
                row=z['p_diag'][tick]
                assert abs(row['params'][2]-prof['lag'])<1e-6
                assert abs(row['params'][3]-prof['decel'])<1e-6
        diag=z['p_diag']
        assert len(diag)==len(dec) and counts['grid_scans']==301
        assert sum(len(q['opts']) for q in diag.values())==counts.get('predictions',0)
        assert sum(q['p']['probe'] for q in diag.values())==counts.get('recovery_probes',0)
        assert sum(q['p']['reverse'] for q in diag.values())==counts.get('reverse_ticks',0)
        assert sum(q['p']['radius'] is not None for q in diag.values())==counts.get('adaptive_clearance',0)
        assert sum(q['p']['request']-q['p']['cap']>1e-6 for q in diag.values())==counts.get('braking_ticks',0)
        assert all(abs(v)<=.85001 and abs(w)<=.80001 and (mode!='bypass' or g>=.08299) for _,mode,_,v,w,g in z['plan_log'])
        for j,(t,action,spare) in enumerate(dec):
            tick=round(t*10)
            q=diag[str(tick)]
            assert q['action']==action
            opts=q['opts']
            assert sum(o[4]=='chosen' for o in opts)==int(action in ('go','release'))
            assert sum(o[4]=='confirm' for o in opts)==int(action=='confirm')
            if action=='blocked':assert q['pick']==-1
            else:assert opts[q['pick']][4] in ('chosen','confirm')
            if action=='release':
                assert j>0 and dec[j-1][1]=='confirm' and abs(t-dec[j-1][0]-.1)<1e-6
                assert min(spare,dec[j-1][2])>=.01
            u,b=fs[tick*2][16:18]
            if action in ('blocked','confirm'):assert u==b==0.
            if action in ('go','release'):
                o=opts[q['pick']]
                v,w=o[6:8] if o[6]!=None else o[:2]
                assert spare>=0 and abs(u-v)<1e-6 and abs(b-w)<1e-6
                if q['p']['reverse']:assert q['p']['probe'] and -.140001<=u<0 and b==0.

def aggregate(rows,distances):
    totals={}
    for a in ALL:
        totals[a]={}
        for s in scenes:
            zz=[row['models'][a][s] for row in rows]
            sums={k:sum(x[k] for x in zz) for k in ['passed','past','stalled','overlap','contact','switches','wrong','follow']}
            means={k:round(st.mean(x[k] for x in zz),5) for k in ['coverage','rmse','correct_pct','peak_s','lost_s']}
            totals[a][s]=dict(**sums,**means,reasons=dict(Counter(k for x in zz for k in x['reasons'])))
    pairs={}
    n=len(rows)
    ix=np.random.default_rng(73185).integers(0,n,size=(10000,n))
    for a in ('B',*ARMS):
        both=[d for d in distances if d['S']['past'] and d[a]['past']]
        regained=[d for d in both if all(d[x]['delay_s'] is not None for x in ('S',a))]
        pairs[a]=dict(both_past=len(both),both_regained=len(regained))
        for items,field in [(both,'gap_at_cross'),(regained,'delay_s')]:
            if items:pairs[a][field]={x:st.median(d[x][field] for d in items) for x in ('S',a)}
        for k in ('passed','past','stalled','wrong','coverage','rmse','lost_s','correct_pct'):
            delta=np.array([float(x['models'][a]['tree'][k])-float(x['models']['S']['tree'][k]) for x in rows])
            pairs[a][k]=dict(delta=float(delta.mean()),ci95=np.percentile(delta[ix].mean(axis=1),[2.5,97.5]).tolist(),
                             lower=(np.flatnonzero(delta<0)+1).tolist(),higher=(np.flatnonzero(delta>0)+1).tolist())
    flags={a:{k:sum(bool(row['models'][a]['tree']['plan_counts'].get(k)) for row in rows)
             for k in ('visibility_ticks','occlusion_ticks','occlusion_return','adaptive_ticks','adaptive_boost','early_lock','early_ticks','lead_ticks','curve_ticks','reverse_ticks')} for a in ALL}
    return dict(results=totals,paired_vs_S=pairs,activation=flags,
        all_three={a:[j for j,x in enumerate(rows,1) if all(x['models'][a][s]['passed'] for s in scenes)] for a in ALL})

def verify(i,row,pack):
    sample=lab.raw(i)
    assert row==sample['metrics']
    refs={a:lab.reference(a,i) for a,root in lab.ROOTS.items()}
    d=dict(round=i,seed=row['condition']['seed'])
    for a in ARMS:
        check(i,sample['records'][a],a,row,refs)
    for a,rec in {**refs,**sample['records']}.items():d[a]=measure(rec)
    if pack:
        result=lab.sources(i)
        result.update(lab.replay(i))
        for a in ALL:
            for s in scenes:
                seq=result[a]['series'][s]
                assert len(seq)==301 and all(x['t']==j/10 for j,x in enumerate(seq))
                assert all(abs(f['gap']-raw[13])<1e-6 for f,raw in zip(seq,(refs.get(a) or sample['records'][a])['frames'][s][::2],strict=True))
        m.atomic(OUT/'bundle'/f'{i:03}.gz',gzip.compress(m.encode(result),compresslevel=3))
    return m.digest(OUT/f'{i:03}.json.gz'),d

def pack(rows):
    tmp=OUT/'review.part'
    with tmp.open('wb') as out:
        html=(HERE/'s_study.html').read_text(encoding='utf-8').split('<script src="ss_view.js">')[0]
        out.write(html.encode())
        out.write(b'<script>window.PACK={list:'+m.encode(rows)+b',csv:"'+base64.b64encode((OUT/'results.csv').read_bytes())+b'",data:new Proxy({},{get:(o,n)=>document.getElementById("r"+n).textContent})}</script>')
        for i in range(1,len(rows)+1):
            data=(OUT/'bundle'/f'{i:03}.gz').read_bytes()
            out.write(f'<script type="application/octet-stream" id="r{i}">'.encode())
            out.write(base64.b64encode(data))
            out.write(b'</script>')
            if i%20==0:print('bundled',i,flush=True)
        for name in ['ss_view.js','ss_live.js']:
            out.write(b'<script>'+ (HERE/name).read_bytes()+b'</script>')
        out.write(b'</html>')
    tmp.replace(OUT/'review.html')

if __name__=='__main__':
    assert lab.protocol()==c.h.read(OUT/'manifest.json')
    hashes={};distances=[];rows=[]
    build='--pack' in sys.argv
    if build:(OUT/'bundle').mkdir(exist_ok=True)
    for i in range(1,101):
        while True:
            live=c.h.read(OUT/'summary.json')
            if len(live)>=i:break
            if '--follow' not in sys.argv:
                print('checked',len(rows),'seeds')
                sys.exit()
            time.sleep(6)
        item=live[i-1]
        hashes[i],d=verify(i,item,build)
        distances.append(d);rows.append(item)
        if i==1 or i%10==0:print('verified',i,flush=True)
    assert rows==c.h.read(OUT/'summary.json')
    assert len({row['condition']['seed'] for row in rows})==100
    assert all(hashes[i]==m.digest(OUT/f'{i:03}.json.gz') for i in hashes)
    assert (OUT/'results.csv').read_bytes()==lab.table(rows)
    with (OUT/'results.csv').open(encoding='utf-8-sig',newline='') as f:table=list(csv.DictReader(f))
    assert len(table)==300
    for j,line in enumerate(table):
        row=rows[j//3];s=scenes[j%3]
        assert line['scene']==s and int(line['seed'])==row['condition']['seed']
        for a in ALL:
            z=row['models'][a][s]
            for k in lab.FIELDS:
                v=z[k];prefix=lab.prefix(a)
                assert line[prefix+'_'+k]==('+'.join(v) if k=='reasons' else '' if v is None else str(v))
    report=aggregate(rows,distances)
    report['paired_vs_RI']={}
    ix=np.random.default_rng(73185).integers(0,100,size=(10000,100))
    for a in ('S',*ARMS):
        stats=report['paired_vs_RI'][a]={}
        for k in ('passed','past','stalled','wrong','coverage','rmse','lost_s','correct_pct'):
            delta=np.array([float(x['models'][a]['tree'][k])-float(x['models']['B']['tree'][k]) for x in rows])
            stats[k]=dict(delta=float(delta.mean()),ci95=np.percentile(delta[ix].mean(axis=1),[2.5,97.5]).tolist(),
                lower=(np.flatnonzero(delta<0)+1).tolist(),higher=(np.flatnonzero(delta>0)+1).tolist())
    m.atomic(OUT/'distance.json',m.encode(distances))
    m.atomic(OUT/'audit.json',m.encode(dict(report,hashes=hashes,verified=len(rows),fresh_trials=len(rows)*9)))
    if build:pack(rows)
    print('checked',len(rows),'paired seeds',report['all_three'])

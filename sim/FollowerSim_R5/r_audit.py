"""Rescore every fresh R frame, validate the matched records and bundle a local offline viewer."""
import sys,json,base64,gzip,csv,statistics as st
from collections import Counter
import l_study_audit
import r_run as lab
from r_run import OUT,HERE,m,c,scenes,r
def check(i,row):
    rec=lab.raw(i)
    full=rec['summary']
    assert lab.short(full)==row and row['condition']==c.plan()[i-1]
    l_study_audit.check(i,full,rec)
    metric=r.prev.prev.summary(rec)
    for a,root in lab.ROOTS.items():
        previous=r.raw(root,i)
        assert previous['summary']['condition']==row['condition']
        assert r.prev.prev.summary(previous)==row['base'][a]
        for s in scenes:
            assert previous['frames'][s][0][35]==rec['frames'][s][0][35]
            if a=='Q':
                old=previous['detections'][s];new=rec['detections'][s]
                assert new[0][0]==old[0][0],(i,s,'initial camera')
                if s!='tree':
                    assert [d[0] for d in old]==[d[0] for d in new],(i,s,'camera')
                    assert [d[1:3] for d in old]==[d[1:3] for d in new],(i,s,'boxes')
    for s,z in full['scores'].items():
        fs=rec['frames'][s]
        assert all(z[k]==v for k,v in metric[s].items())
        assert len(z['l_trace'])==301 and len(z['l_hud'])==z['tracking']['images']==151
        assert all(len(d[1])==len(d[3]) for d in rec['detections'][s])
        assert z['fused']==sum(x[1] in ('joint','scan_only') for x in z['l_trace'])
        counts=z['plan_counts']
        dec=z['l_decisions']
        profiles=z['q_info']
        assert sum(q['catch'] for q in profiles.values())==counts.get('post_catch',0)
        assert sum(q['exit'] for q in profiles.values())==counts.get('exit_ticks',0)
        if s!='tree':assert not any(counts.get(k,0) for k in ('exit_ticks','post_catch','momentum_ticks'))
        for key in ('early','lead','curve'):
            assert sum(bool(v.get(key)) for v in profiles.values())==counts.get(key+'_ticks',0)
        for tick,prof in profiles.items():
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
    return m.digest(OUT/f'{i:03}.json.gz')
def aggregate(rows):
    totals={}
    for a in 'AQR':
        totals[a]={}
        for s in scenes:
            zz=[(row['scores'] if a=='R' else row['base'][a])[s] for row in rows]
            sums={k:sum(x[k] for x in zz) for k in ['passed','past','stalled','overlap','contact','switches','wrong','follow']}
            means={k:round(st.mean(x[k] for x in zz),5) for k in ['coverage','rmse','correct_pct','peak_s','lost_s']}
            totals[a][s]=dict(**sums,**means,reasons=dict(Counter(k for x in zz for k in x['reasons'])))
    pairs={}
    for a in 'AQ':
        pairs[a]={}
        for k in ('passed','past','stalled','wrong'):
            pairs[a][k]=dict(off=[j for j,x in enumerate(rows,1) if x['base'][a]['tree'][k] and not x['scores']['tree'][k]],
                             on=[j for j,x in enumerate(rows,1) if not x['base'][a]['tree'][k] and x['scores']['tree'][k]])
    flags={k:[j for j,x in enumerate(rows,1) if x['scores']['tree']['plan_counts'].get(k)] for k in
           ('early_lock','early_ticks','lead_ticks','curve_ticks','braking_ticks','adaptive_clearance','recovery_probes','reverse_ticks','recovery_starts','post_catch','post_boost','post_unwind','momentum_ticks','exit_ticks')}
    ticks={k:sum(x['scores']['tree']['plan_counts'].get(k,0) for x in rows) for k in flags}
    return dict(results=totals,pairs=pairs,activation=flags,ticks=ticks,
        unmatched_initial={s:[i for i,x in enumerate(rows,1) if not x['paired'][s]['first']] for s in scenes},
        control_frames_equal={s:sum(x['paired'][s]['same_jpg']==151 for x in rows) for s in scenes},
        all_three={a:sum(all((x['scores'] if a=='R' else x['base'][a])[s]['passed'] for s in scenes) for x in rows) for a in 'AQR'})
def pack(rows):
    tmp=OUT/'review.part'
    with tmp.open('wb') as out:
        html=(HERE/'r.html').read_text(encoding='utf-8').split('<script src="r_view.js">')[0]
        out.write(html.encode())
        out.write(b'<script>window.PACK={list:'+m.encode(rows)+b',csv:"'+base64.b64encode((OUT/'results.csv').read_bytes())+b'",data:new Proxy({},{get:(o,n)=>document.getElementById("r"+n).textContent})}</script>')
        for i in range(1,len(rows)+1):
            data=lab.sources(i)
            data['R']=lab.replay(i)
            out.write(f'<script type="application/octet-stream" id="r{i}">'.encode())
            out.write(base64.b64encode(gzip.compress(m.encode(data),compresslevel=3)))
            out.write(b'</script>')
            if i%20==0:print('bundled',i,flush=True)
        for name in ['r_view.js','r_live.js']:
            out.write(b'<script>'+ (HERE/name).read_bytes()+b'</script>')
        out.write(b'</html>')
    tmp.replace(OUT/'review.html')
if __name__=='__main__':
    rows=c.h.read(OUT/'summary.json')
    report=aggregate(rows)
    print('seeds',len(rows),'totals',json.dumps(report['results']['R']),'activations',report['ticks'],flush=True)
    if '--stats' in sys.argv:sys.exit()
    assert lab.protocol()==c.h.read(OUT/'manifest.json')
    hashes={}
    for i,row in enumerate(rows,1):
        hashes[i]=check(i,row)
        if i%10==0:print('verified',i,flush=True)
    if len(rows)==100:
        with (OUT/'results.csv').open(encoding='utf-8-sig',newline='') as f:table=list(csv.DictReader(f))
        assert len(table)==300
        for j,line in enumerate(table):
            row=rows[j//3];s=scenes[j%3]
            assert line['scene']==s and int(line['seed'])==row['condition']['seed']
            for a in 'AQR':
                z=(row['scores'] if a=='R' else row['base'][a])[s]
                for k in c.FIELDS+['peak_s','stalled','past','hold_s','far_hold_s','min_gap_m','reasons']:
                    v=z[k]
                    assert line[('HP' if a=='A' else a)+'_'+k]==('+'.join(v) if k=='reasons' else '' if v is None else str(v))
        m.atomic(OUT/'audit.json',m.encode(dict(report,hashes=hashes,verified=len(rows))))
        if '--pack' in sys.argv:pack(rows)
    print('checked',len(rows),'paired seeds')

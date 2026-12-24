"""Validate each finished pair against the locked plan and compute paired statistics."""
from holdout import OUT,N,ARMS,m,read,filename,summary_path,unpack,manifest,paired
import math,statistics,sys,json,time,random
from collections import Counter
from pathlib import Path

def check_one(i,cond):
    row,data=unpack(i)
    assert row==read(summary_path(i)) and row['condition']==cond
    counts=Counter()
    cases=[]
    for s in m.ORDER:
        fa,fb=[data[k][s]['frames'] for k in ARMS]
        da,db=[data[k][s]['detections'] for k in ARMS]
        assert len(fa)==len(fb)==601 and len(da)==len(db)==151
        assert fa[0][:14]==fb[0][:14] and da[0]==db[0] and fa[0][35]==fb[0][35]
        shared=row['A']['scores'][s]['shared']
        assert 1<=shared<=151 and shared==row['B']['scores'][s]['shared']
        assert sum(x==y for x,y in zip(da,db))>=shared
        assert all(x[9:13]==y[9:13] for x,y in zip(fa,fb))
        counts['inferences']+=302-shared
        counts['shared']+=shared
        if shared<151:counts['diverged']+=1
        event=dict(round=i,scene=s,seed=cond['seed'],rough_mm=cond['rough'],delay_s=cond['delay'],shared=shared)
        for k,fs,ds in [('A',fa,da),('B',fb,db)]:
            z=row[k]['scores'][s]
            assert len({d[0] for d in ds})>10
            assert 'trim' not in z['steering']
            if not any(x[32] for x in fs):
                assert z['fused']==0 and z['adaptive_calls']==0 and not z['steering'].get('calls',0)
                assert 'fusion' in z['reasons'] and not z['passed']
                counts[k+'_no_fusion']+=1
            else:
                assert z['fused']>0 and z['adaptive_calls']>0 and z['steering']['calls']>0
            if k=='A':assert 'hold' not in z['tracking']
            for j,f in enumerate(fs):
                assert len(f)==36 and abs(f[0]-j/20)<1e-6
                gap=math.hypot(f[9]-f[1]-.226*math.cos(f[8]),f[10]-f[2]-.226*math.sin(f[8]))-.2
                assert abs(gap-f[13])<.000004
                if not j%2:assert f[33]==len(f[35])
                if not j%4:
                    digest,boxes,centers=ds[j//4]
                    assert len(digest)==64 and all(250<=b[4]<=1000 for b in boxes)
                    mask=s=='loss' and 200<=j<280
                    assert f[34]==([] if mask else boxes)
                    assert bool(f[22])==(bool(centers) and not mask)
            rmse=math.sqrt(sum((x[13]-1.2)**2 for x in fs)/601)
            cov=100*sum(.9-1e-9<=x[13]<=1.5+1e-9 for x in fs)/601
            contact=any(x[24]=='CONTACT' for x in fs)
            passed=cov>=85 and rmse<=.26 and not contact and any(x[32] for x in fs)
            assert passed==z['passed'] and contact==z['contact']
            assert abs(z['coverage']-cov)<1e-8 and abs(z['rmse']-rmse)<1e-8
            assert sum(f[22] for f in fs[::4])==z['hits'] and z['images']==151
            assert sum(x[24]=='LOST' for x in fs[:-1])/20==z['lost_s']
            assert sum(abs(x[15])>math.radians(35) for x in fs[:-1])/20==z['off_axis_s']
            assert abs(z['peak_deg']-max(math.degrees(abs(x[15])) for x in fs))<1e-6
            lost=False
            for f in fs:
                if f[24]=='LOST':
                    if not lost:counts[k+'_episodes']+=1
                    lost=True
                elif lost and f[32]:
                    counts[k+'_resumed']+=1
                    counts[k+'_within_20cm']+=int(abs(f[13]-f[23])<=.2)
                    lost=False
            counts[k+'_unresolved']+=int(lost)
            counts[k+'_outlier']+=sum(x[32] and abs(x[13]-x[23])>.2 for x in fs)
            for field in ('passed','coverage','rmse','lost_s','peak_deg'):
                event[k+'_'+field]=z[field]
            for field in ('hold','confirmed_after_timeout','expired'):
                event[k+'_'+field]=z['tracking'].get(field,0)
        if shared<151 or event['A_lost_s'] or event['B_lost_s'] or event['B_hold'] or event['A_passed']!=event['B_passed']:cases.append(event)
    for k in ARMS:
        assert row[k]['condition']==cond and row[k]['passed']==sum(z['passed'] for z in row[k]['scores'].values())
    return dict(sha256=row['sha256'],counts=counts,cases=cases)

def aggregate(rows,k):
    scores=[(r['condition'],s,z) for r in rows for s,z in r[k]['scores'].items()]
    def group(xs):
        if not xs:return {}
        return dict(n=len(xs),passed=sum(z['passed'] for z in xs),
                    lost_trials=sum(z['lost_s']>0 for z in xs),lost_s=round(sum(z['lost_s'] for z in xs),3),
                    off_axis_s=round(sum(z['off_axis_s'] for z in xs),3),
                    contact=sum(z['contact'] for z in xs),
                    no_fusion=sum(not z['fused'] for z in xs),
                    median_rmse=statistics.median(z['rmse'] for z in xs),
                    p95_rmse=sorted(z['rmse'] for z in xs)[math.ceil(.95*len(xs))-1],
                    mean_rmse=statistics.mean(z['rmse'] for z in xs),
                    hold=sum(z['tracking'].get('hold',0) for z in xs),
                    confirmed=sum(z['tracking'].get('confirmed_after_timeout',0) for z in xs))
    return dict(**group([z for _,_,z in scores]),all_five=sum(r[k]['passed']==5 for r in rows),
                scenes={s:group([x for _,sc,x in scores if sc==s]) for s in m.ORDER},
                rough32=group([z for c,_,z in scores if c['rough']>=32]))

def analyze(rows,counts,cases):
    n=len(rows)
    deltas=[r['B']['passed']-r['A']['passed'] for r in rows]
    changes=[(r['condition']['round'],s,r['B']['scores'][s]['passed']) for r in rows for s in m.ORDER if r['A']['scores'][s]['passed']!=r['B']['scores'][s]['passed']]
    gained=sum(x[-1] for x in changes)
    report=dict(rounds=n,counts=counts,A=aggregate(rows,'A'),B=aggregate(rows,'B'),gained=gained,regressed=len(changes)-gained,
                delta_pp=sum(deltas)*20/n,changes=changes,cases=cases)
    if n==N:
        from physics import np
        seconds=[sum(r['B']['scores'][s]['lost_s']-r['A']['scores'][s]['lost_s'] for s in m.ORDER) for r in rows]
        rng=np.random.default_rng(104729)
        samples=rng.integers(0,n,(10000,n),dtype=np.int32)
        report['delta_pp_95']=np.percentile(np.array(deltas)[samples].mean(axis=1)*20,[2.5,97.5]).tolist()
        report['delta_lost_s_per_round_95']=np.percentile(np.array(seconds)[samples].mean(axis=1),[2.5,97.5]).tolist()
        report['plan_sha256']=m.digest(OUT/'manifest.json')
    return report

def main():
    cfg=manifest()
    assert cfg==read(OUT/'manifest.json')
    assert len(set(x['seed'] for x in cfg['plan'])-set(cfg['excluded']))==N
    checks=OUT/'checks'
    checks.mkdir(exist_ok=True)
    rows=[];counts=Counter();cases=[]
    for i,cond in enumerate(cfg['plan'],1):
        while not summary_path(i).exists():
            if '--watch' not in sys.argv:return
            time.sleep(8)
        row=read(summary_path(i))
        path=checks/summary_path(i).name
        if path.exists() and '--full' not in sys.argv:
            result=read(path)
            assert result['sha256']==row['sha256']==m.digest(filename(i))
        else:
            result=check_one(i,cond)
            m.atomic(path,m.encode(result))
        assert row['condition']==cond
        rows.append(row);counts.update(result['counts']);cases.extend(result['cases'])
        if i%10==0 or not summary_path(i+1).exists():
            report=analyze(rows,counts,cases)
            m.atomic(OUT/'audit-progress.json',m.encode(report))
            if i%100==0:print(i,report['A']['passed'],report['B']['passed'],flush=True)
    for _ in range(60):
        if rows==read(OUT/'summary.json') and paired(rows)==(OUT/'paired.csv').read_bytes():break
        time.sleep(1)
    else:raise RuntimeError('Summary or CSV mismatch')
    assert counts['shared']+counts['inferences']==N*1510
    m.atomic(OUT/'audit.json',json.dumps(report,indent=2).encode())
    print('Verified',len(rows),'rounds')
if __name__=='__main__':main()

"""Recompute scores from every raw frame, then estimate paired effects by seed."""
import json,math,csv,statistics,base64,sys
from collections import Counter
import g_study as lab
from g_study import m,c,ALL,ARMS,HERE,OUT
from guard_audit import clearance

# Adapted from crowd_audit.check to operate directly on the four records.
def check(i,row,record):
    assert record['summary']==row and c.plan()[i-1]==row['condition']
    frames={}
    for s in c.SCENES:
        fs=record['frames'][s]
        dets=record['detections'][s]
        z=row['scores'][s]
        assert len(fs)==601 and len(dets)==151
        assert all(len(bytes.fromhex(d[0]))==32 and d[1]==f[34] and len(d[1])==len(d[2]) for f,d in zip(fs[::4],dets))
        path0,guests,oak=c.trajectory(s,row['condition'])
        count=Counter();prev=None;idsw=back=pub=0;first=None;last=-100;value='-';firstperson=None
        for j,f in enumerate(fs):
            assert len(f)==42 and f[0]==j/20 and f[36]==guests[j][:2] and f[37]==oak
            assert all(abs(a-b)<.000001 for a,b in zip(f[9:13],path0[j]))
            assert (f[35] is not None)==(j%2==0) and bool(f[38])==bool(f[32])
            assert tuple(f[40:])==c.checks(f)
            for cx,r,k in f[38]:
                pub+=1
                assert k==c.label(f,cx,r)
                last=j;value=k
                if k in ('T','D'):
                    if firstperson is None:firstperson=k
                    if k=='D' and first is None:first=f[0]
                    if prev and prev!=k:
                        idsw+=k=='D';back+=k=='T'
                    prev=k
            assert f[39]==(value if j-last<=7 else '-')
            if j<600:count[f[39]]+=1
        assert pub==z['fused'] and idsw==z['switches'] and back==z['returns']
        assert z['wrong']==(first is not None) and z['wrong_first']==(firstperson=='D')
        assert z['first_wrong']==first and z['correct_pct']==count['T']/6
        for tag,key in [('D','wrong_s'),('O','object_s'),('?','unknown_s'),('-','absent_s')]:
            assert z[key]==count[tag]/20
        assert z['lost_s']==sum(f[24]=='LOST' for f in fs[:-1])/20
        assert z['blocked_s']==sum(f[40] for f in fs[:-1])/20
        assert z['overlap']==any(f[41] for f in fs) and z['final']==fs[-1][39]
        rmse=math.sqrt(statistics.mean((f[13]-1.2)**2 for f in fs))
        band=sum(.899999999<=f[13]<=1.500000001 for f in fs)/601
        assert abs(rmse-z['rmse'])<1e-9 and abs(100*band-z['coverage'])<1e-9
        follow=bool(pub and band>=.85 and rmse<=.26 and not any(f[24]=='CONTACT' for f in fs))
        assert follow==z['follow']
        assert z['passed']==(follow and first is None and count['T']>=510 and fs[-1][39]=='T' and not z['overlap'])
        c.h.validate_calls(z)
        assert 'trim' not in z['steering']
        frames[s]=[c.mini(f) for f in fs]
    return frames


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
            if arm!='G':
                total['changes']=[(i,k,r[arm][k]['passed']) for i,r in enumerate(rows,1) for k in scenes if r[arm][k]['passed']!=r['G'][k]['passed']]
                total['paired']={key:paired([sum(r[arm][k][key]-r['G'][k][key] for k in scenes)/len(scenes) for r in rows])
                                for key in ['passed','lost_s','far_hold_s','hold_s','overlap','coverage','rmse']}
            part[s]=total
    return res

def verify(i,row):
    pack=lab.read(OUT,i)
    assert pack['condition']==c.plan()[i-1] and pack['metrics']==row
    records={'G':lab.read(lab.ref.OUT,i),**pack['records']}
    frames={};events={}
    assert tuple(records)==ALL
    for a,rec in records.items():
        full=rec['summary']
        assert lab.summary(rec)==row[a]
        assert full['passed']==sum(z['passed'] for z in full['scores'].values())
        fresh=check(i,full,rec)
        for s,z in full['scores'].items():
            trace=z['g_trace'];log=z['plan_log']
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
            if a=='memory_off':assert not counts.get('memory_commands') and not counts.get('memory_scans')
            if a=='terrain_off':assert not counts.get('terrain_ticks')
            for j,f in enumerate(fresh[s]):
                f.extend([trace[j//2][1],modes.get((j//2)/10,'')])
                if f[15]=='search':assert not f[13]
            assert rec['frames'][s][0][35]==records['G']['frames'][s][0][35]
            assert rec['detections'][s][0]==records['G']['detections'][s][0]
            if a!='G':assert all(f[8:13]==b[8:13] for f,b in zip(fresh[s],frames['G'][s]))
        events[a]=min((clearance(f),f[0]) for f in rec['frames']['tree'])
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
        frames.append(f);events.append(e)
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
    report=dict(summary=res,hashes=hashes,tree_min_gap_and_time=events,reference=lab.ref.OUT.name,
                files={k:m.digest(OUT/k) for k in ('manifest.json','summary.json','results.csv')})
    m.atomic(OUT/'audit.json',m.encode(report))
    payload=dict(history=rows,frames=frames,plan=c.plan(),csv=base64.b64encode((OUT/'results.csv').read_bytes()).decode())
    html=(HERE/'g_study.html').read_text(encoding='utf-8')
    js=(HERE/'g_study.js').read_text(encoding='utf-8')
    html=html.replace('<script type="module" src="./g_study.js"></script>','<script>window.RECORD='+m.encode(payload).decode()+'</script><script type="module">'+js+'</script>')
    m.atomic(OUT/'review.html',html.encode())
    print('verified 1200 cases / 300 CSV rows and created replay')
if __name__=='__main__':main()

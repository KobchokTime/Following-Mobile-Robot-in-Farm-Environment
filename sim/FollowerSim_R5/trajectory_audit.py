"""Check C and D independently from their original gzip records, then pair by seed."""
from collections import Counter
import csv,base64,gzip,json,sys,statistics
from unittest.mock import patch
import trajectory_run as r
import crowd_audit as old
import crowd_events as events
from trajectory_run import m,c,OUT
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
def check(i,row):
    pair=[];evt={}
    for arm,root,plain,label in [('C',r.prev.OUT,r.prior[i-1],'c_trace'),('D',OUT,row,'d_trace')]:
        rec=json.loads(gzip.decompress((root/f'{i:03}.json.gz').read_bytes()))
        full=rec['summary']
        with patch.object(old,'root',root):fresh,digest=old.check(i,full)
        for s,z in full['scores'].items():
            trace=z.pop(label)
            assert len(trace)==301 and all(v[0]==j/10 for j,v in enumerate(trace))
            assert sum(v[1] in ('joint','scan_only') for v in trace)==z['fused']
            assert z['tracking']['images']==151
            assert all(len(ids)==len(boxes) for _,boxes,_,ids in rec['detections'][s])
            if arm=='D':
                logs=z.pop('d_events')
                assert sum(v[1]=='return' for v in logs)==z['tracking'].get('trajectory_return',0)
                assert sum(v[1]=='search' for v in trace)==z['tracking'].get('search',0)
            for j,f in enumerate(fresh[s]):
                f.append(trace[j//2][1])
                if f[15]=='search':assert not f[13]
        assert full==plain
        pair.append(fresh)
        evt[arm]=after_tree(rec['frames']['tree'])
        if arm=='C':ref=rec
        else:
            for s in c.SCENES:
                assert ref['frames'][s][0][35]==rec['frames'][s][0][35]
                assert ref['detections'][s][0]==rec['detections'][s][0]
                for left,right in zip(pair[0][s],fresh[s]):
                    assert left[0]==right[0] and left[8:13]==right[8:13]
    return pair,digest,evt
def offline(rows,frames):
    payload=dict(history=[r.light(z) for z in rows],C=[r.light(z) for z in r.prior],
        plan=c.plan(),frames=frames,csv=base64.b64encode((OUT/'results.csv').read_bytes()).decode())
    html=(r.HERE/'trajectory.html').read_text(encoding='utf-8')
    js=(r.HERE/'trajectory.js').read_text(encoding='utf-8')
    html=html.replace('<script type="module" src="./trajectory.js"></script>','<script>window.RECORD='+m.encode(payload).decode()+'</script><script type="module">'+js+'</script>')
    m.atomic(OUT/'review.html',html.encode())
def main():
    rows=c.h.read(OUT/'summary.json')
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
        for tag,arm in [('C',r.prior),('D',rows)]:
            z=arm[i]['scores'][s]
            assert all(line[tag+'_'+k]==('' if z[k] is None else str(z[k])) for k in c.FIELDS)
            assert line[tag+'_reasons']=='+'.join(z['reasons'])
    np=m.np
    delta=np.array([y['passed']-x['passed'] for x,y in zip(r.prior,rows)])
    ci=np.percentile(np.random.default_rng(1402).choice(delta,(10000,100)).mean(axis=1)*100/3,[2.5,97.5])
    calls=sum((Counter(z['tracking']) for row in rows for z in row['scores'].values()),Counter())
    res=dict(rounds=100,trials_per_arm=300,hashes=hashes,C=old.stats(r.prior),D=st,
       tracking=calls,paired_pass_pp_95=ci.tolist(),tree_events=trees,
       files={k:m.digest(OUT/k) for k in ('summary.json','manifest.json','results.csv')})
    print('paired bootstrap CI',ci,'tracking',calls)
    m.atomic(OUT/'audit.json',m.encode(res))
    offline(rows,frames)
if __name__=='__main__':main()



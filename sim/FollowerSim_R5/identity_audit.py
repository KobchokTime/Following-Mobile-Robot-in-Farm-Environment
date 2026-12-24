"""Check B and C independently from their original gzip records, then pair by seed."""
from collections import Counter
import csv,base64,gzip,json,sys,statistics
from unittest.mock import patch
import identity_run as r
import crowd_audit as old
import crowd_events as events
from identity_run import m,c,OUT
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
def check(i,row):
    b,_=old.check(i,r.prior[i-1])
    rec=json.loads(gzip.decompress((OUT/f'{i:03}.json.gz').read_bytes()))
    full=rec['summary']
    with patch.object(old,'root',OUT):fresh,digest=old.check(i,full)
    for s,z in full['scores'].items():
        trace=z.pop('c_trace')
        assert len(trace)==301 and all(v[0]==j/10 for j,v in enumerate(trace))
        assert sum(v[1] in ('joint','scan_only') for v in trace)==z['fused']
        assert z['tracking']['images']==151
        assert all(len(ids)==len(boxes) for _,boxes,_,ids in rec['detections'][s])
        for left,right in zip(b[s],fresh[s]):
            assert left[0]==right[0] and left[8:13]==right[8:13]
    assert full==row
    return [b,fresh],digest,events.describe(rec['frames']['tree'])
def offline(rows,frames):
    payload=dict(history=[r.light(z) for z in rows],B=[r.light(z) for z in r.prior],
        plan=c.plan(),frames=frames,csv=base64.b64encode((OUT/'results.csv').read_bytes()).decode())
    html=(r.HERE/'identity.html').read_text(encoding='utf-8')
    js=(r.HERE/'identity.js').read_text(encoding='utf-8')
    html=html.replace('<script type="module" src="./identity.js"></script>','<script>window.RECORD='+m.encode(payload).decode()+'</script><script type="module">'+js+'</script>')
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
        for tag,arm in [('B',r.prior),('C',rows)]:
            z=arm[i]['scores'][s]
            assert all(line[tag+'_'+k]==('' if z[k] is None else str(z[k])) for k in c.FIELDS)
            assert line[tag+'_reasons']=='+'.join(z['reasons'])
    np=m.np
    delta=np.array([y['passed']-x['passed'] for x,y in zip(r.prior,rows)])
    ci=np.percentile(np.random.default_rng(1402).choice(delta,(10000,100)).mean(axis=1)*100/3,[2.5,97.5])
    calls=sum((Counter(z['tracking']) for row in rows for z in row['scores'].values()),Counter())
    res=dict(rounds=100,trials_per_arm=300,hashes=hashes,B=old.stats(r.prior),C=st,
       tracking=calls,paired_pass_pp_95=ci.tolist(),tree_events=trees,
       files={k:m.digest(OUT/k) for k in ('summary.json','manifest.json','results.csv')})
    print('paired bootstrap CI',ci,'tracking',calls)
    m.atomic(OUT/'audit.json',m.encode(res))
    offline(rows,frames)
if __name__=='__main__':main()

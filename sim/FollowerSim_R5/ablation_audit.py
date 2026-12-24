"""Recompute outcomes and detector cache boundaries from raw R5 data."""
from ablation import *
import statistics,random
from collections import Counter
from math import hypot,sin,cos
cfg=setup()
assert cfg==read(OUT/'manifest.json')
rows=read(OUT/'summary.json')
n=len(rows)
assert n==100 or ('--partial' in sys.argv and n>0)
assert [x['condition'] for x in rows]==m.plan()[:n]
arms='ABCD'
def summary(k,sub):
    z=[r['scores'][k][s] for r in sub for s in SCENES]
    return dict(passed=sum(x['passed'] for x in z),all5=sum(all(x['passed'] for x in r['scores'][k].values()) for r in sub),
              scene={s:sum(r['scores'][k][s]['passed'] for r in sub) for s in SCENES},
              lost_trials=sum(x['lost_s']>0 for x in z),lost_s=round(sum(x['lost_s'] for x in z),3),
              off_axis_s=round(sum(x['off_axis_s'] for x in z),3),
              median_rmse=statistics.median(x['rmse'] for x in z),
              p95_rmse=sorted(x['rmse'] for x in z)[math.ceil(len(z)*.95)-1],
              contacts=sum(x['contact'] for x in z),rough_pass=sum(x['passed'] for r in sub if r['condition']['rough']>=32 for x in r['scores'][k].values()))
def paired(k,l):
    changes=[sum(r['scores'][l][s]['passed']-r['scores'][k][s]['passed'] for s in SCENES) for r in rows]
    diffs=[(i+1,s,r['scores'][l][s]['passed']) for i,r in enumerate(rows) for s in SCENES if r['scores'][l][s]['passed']!=r['scores'][k][s]['passed']]
    rng=random.Random(20261218)
    samples=sorted(20*sum(rng.choices(changes,k=n))/n for _ in range(10000))
    return dict(delta_pp=20*sum(changes)/n,bootstrap_95_pp=[samples[249],samples[9749]],gains=sum(d[2] for d in diffs),
                regressions=sum(not d[2] for d in diffs),changes=diffs)
a={k:summary(k,rows) for k in arms}
print(n,a,flush=True)
stats=Counter()
raw={}
branches=[]
plots=[]
tails=[]
for i,r in enumerate(rows,1):
    path=OUT/file(i)
    raw[path.name]=m.digest(path)
    doc=gz(path)
    assert doc['condition']==r['condition']
    data=doc['arms']
    for k in REF:data[k]=archive(k,i)
    item,lines=compact(i,data)
    assert item==r and lines==read(OUT/f'plot{i}.json')
    plots.append(lines)
    for s in SCENES:
        ref=data['A']['frames'][s]
        for k in arms:
            z=r['scores'][k][s]
            fs=data[k]['frames'][s] if k in REF else data[k][s]['frames']
            ds=data[k]['detections'][s] if k in REF else data[k][s]['detections']
            assert len(fs)==601 and len(ds)==151
            assert fs[0][:14]==ref[0][:14]
            if k in MATCH:
                src=data[MATCH[k]]
                cache=z['cached']
                sc=data[k][s]['score']
                assert sc['adaptive_calls'] and sc['steering']['calls']
                assert ('trim' in sc['steering'])==(k=='C')
                if k=='C':assert 'hold' not in sc['tracking']
                assert 0<=cache<=151 and ds[:cache]==src['detections'][s][:cache]
                old=src['frames'][s]
                for j in range(cache):
                    assert fs[4*j][:13]==old[4*j][:13]
                for j in range(max(0,cache-1)*4):
                    assert fs[j][:22]==old[j][:22] and fs[j][35]==old[j][35]
                stats[k+'_cached']+=cache
                stats[k+'_fresh']+=151-cache
                if cache!=151:branches.append([k,i,s,cache,151-cache])
                if sc['tracking'].get('hold'):tails.append([k,i,s,sc['tracking'].get('confirmed_after_timeout',0)])
            for j,x in enumerate(fs):
                assert len(x)==36 and abs(x[0]-.05*j)<1e-6
                assert x[9:13]==ref[j][9:13]
                gap=hypot(x[9]-x[1]-.226*cos(x[8]),x[10]-x[2]-.226*sin(x[8]))-.2
                assert abs(gap-x[13])<.000004
                if j%2==0:assert x[33]==len(x[35])
                if j%4==0:
                    sha,boxes,centroids=ds[j//4]
                    assert len(sha)==64 and all(250<=box[4]<=1000 for box in boxes)
                    mask=s=='loss' and 200<=j<280
                    assert x[34]==([] if mask else boxes) and bool(x[22])==(not mask and bool(centroids))
            cov=sum(.9-1e-9<=x[13]<=1.5+1e-9 for x in fs)*100/601
            rmse=math.sqrt(sum((x[13]-1.2)**2 for x in fs)/601)
            lost=sum(x[24]=='LOST' for x in fs[:-1])/20
            contact=any(x[24]=='CONTACT' for x in fs)
            passed=cov>=85 and rmse<=.26 and not contact and any(x[32] for x in fs)
            assert abs(rmse-z['rmse'])<1e-8 and abs(cov-z['coverage'])<1e-8 and abs(z['lost_s']-lost)<1e-6
            assert passed==z['passed'] and contact==z['contact']
            assert abs(z['peak_deg']-max(math.degrees(abs(x[15])) for x in fs))<1e-6
            assert abs(z['off_axis_s']-sum(abs(x[15])>math.radians(35) for x in fs[:-1])/20)<1e-6
            stats[k+'_trials']+=1
print(stats,branches,tails)
report=dict(rounds=n,arms=a,raw_files=raw,counts=stats,branches=branches,holds=tails,
            paired={k+l:paired(k,l) for k,l in ('AB','AC','AD','BD','CD','BC')})
if n==100:
    ab=list(csv.DictReader((OUT/'paired.csv').read_text(encoding='utf-8-sig').splitlines()))
    assert len(ab)==500
    for j,entry in enumerate(ab):
        assert int(entry['round'])==1+j//5 and entry['scene']==SCENES[j%5]
        for k in arms:
            for field,val in rows[j//5]['scores'][k][entry['scene']].items():
                assert entry[k+'_'+field]==('' if val is None else str(val))
    m.atomic(OUT/'audit.json',json.dumps(report,indent=2).encode())
    page=(HERE/'ablation.html').read_text(encoding='utf-8')
    changed=[i for i,r in enumerate(rows,1) if any(len({r['scores'][k][s]['passed'] for k in arms})>1 for s in SCENES)]
    links=''.join(f'<button onclick="show({i})">{i}</button>' for i in changed)
    page=page.replace('<div id="grid"></div>','<div id="grid"></div><div class="row" style="margin:10px 0"><small>รอบที่ผลผ่านต่างกัน</small>'+links+'</div>')
    page=page.replace("$('csv').hidden=true;","$('csv').href='data:text/csv;charset=utf-8;base64,'+embeddedCSV;")
    import base64
    page=page.replace('const offline=null',"const embeddedCSV='"+base64.b64encode((OUT/'paired.csv').read_bytes()).decode()+"'\nconst offline=null")
    page=page.replace('const offline=null','const offline='+m.encode(dict(items=rows,plots=plots)).decode())
    m.atomic(OUT/'review.html',page.encode())
    print(report['paired'])

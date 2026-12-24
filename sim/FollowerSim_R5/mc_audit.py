"""Verify complete Monte Carlo archives without relying on UI or last-frame numbers."""
import csv, gzip, json, math, statistics, sys, hashlib
from collections import Counter
from pathlib import Path

root=Path(__file__).resolve().parent/'mc100'
cfg=json.loads((root/'manifest.json').read_bytes())
assert cfg['goals']==dict(gap=1.2,tol=.3,band=85,rmse=.26)
assert cfg['conf_effective']==.25 and cfg['conf']==.45
assert cfg['sync']==dict(lidar_edge_deg=35,lidar_track_after_s=.2)
assert all(cfg['params'][k]==v for k,v in dict(gain=1.15,turn=1.2,brake=1.,ff=1.4,gap=1.2,delay=.2).items())
assert len({p['seed'] for p in cfg['plan']})==100
scenes=cfg['scenes']
assert scenes==['slalom','straight','stop','bend','loss']
records=json.loads((root/'summary.json').read_bytes())
n=len(records)
if '--partial' not in sys.argv:assert n==100
assert n and n<=100
csvrows=list(csv.DictReader((root/'results.csv').read_text(encoding='utf-8-sig').splitlines()))
assert len(csvrows)>=5*n
count=Counter()
summary=[]
hashes={}
for i,rec in enumerate(records):
    file=root/f'{i+1:03}.json.gz'
    raw=file.read_bytes()
    hashes[file.name]=hashlib.sha256(raw).hexdigest()
    r=json.loads(gzip.decompress(raw))
    assert r['summary']==rec and rec['condition']==cfg['plan'][i]
    assert rec['passed']==sum(x['passed'] for x in rec['scores'].values())
    for j,s in enumerate(scenes):
        scores=rec['scores'][s]
        rows=r['frames'][s]
        detections=r['detections'][s]
        assert len(rows)==601 and len(detections)==scores['images']==151
        assert len({d[0] for d in detections})>10
        gaps=[]
        for k,f in enumerate(rows):
            assert len(f)==36 and abs(k/20-f[0])<1e-6
            assert all(math.isfinite(v) for v in f[:22])
            gap=math.hypot(f[9]-f[1]-.226*math.cos(f[8]),f[10]-f[2]-.226*math.sin(f[8]))-.2
            assert abs(gap-f[13])<.000004
            gaps.append(f[13])
            if k%2==0:
                assert isinstance(f[35],list) and f[33]==len(f[35])
            if k%4==0:
                digest,boxes,centroids=detections[k//4]
                assert len(digest)==64 and all(250<=box[4]<=1000 for box in boxes)
                count['frames']+=1
                count['boxes_under_045']+=sum(box[4]<450 for box in boxes)
                mask=s=='loss' and 200<=k<280
                assert f[34]==([] if mask else boxes) and bool(f[22])==(not mask and bool(centroids))
        assert sum(f[22] for f in rows[::4])==scores['hits']
        if s=='loss':assert all(not f[22] for f in rows[200:280])
        rmse=math.sqrt(statistics.mean((x-1.2)**2 for x in gaps))
        cov=100*sum(.9-1e-9<=x<=1.5+1e-9 for x in gaps)/601
        contact=any(x[24]=='CONTACT' for x in rows)
        fused=any(x[32] for x in rows)
        passed=cov>=85 and rmse<=.26 and not contact and fused
        assert abs(rmse-scores['rmse'])<1e-8 and abs(cov-scores['coverage'])<1e-8
        assert passed==scores['passed'] and contact==scores['contact']
        z=csvrows[i*5+j]
        assert int(z['round'])==i+1 and z['scene']==s and float(z['rmse'])==scores['rmse']
        assert (z['passed']=='True')==passed and float(z['coverage'])==cov
        summary.append(dict(**rec['condition'],scene=s,passed=passed,rmse=rmse,coverage=cov,
                        contact=contact,missed_s=scores['lost'],lost_s=sum(f[24]=='LOST' for f in rows[:-1])*.05,
                        no_fusion=not fused,dropout_fused_frames=sum(f[32] for f in rows[200:280]) if s=='loss' else None))
def group(items):
    if not items:return None
    return dict(n=len(items),passed=sum(x['passed'] for x in items),contact=sum(x['contact'] for x in items),
                no_fusion=sum(x['no_fusion'] for x in items),
                lost_state=sum(x['lost_s']>0 for x in items),rmse_fails=sum(x['rmse']>.26 for x in items),
                coverage_fails=sum(x['coverage']<85 for x in items),
                median_rmse=statistics.median(x['rmse'] for x in items),
                p95_rmse=sorted(x['rmse'] for x in items)[math.ceil(.95*len(items))-1],
                median_coverage=statistics.median(x['coverage'] for x in items))
report=dict(completed_rounds=n,passed_all=sum(r['passed']==5 for r in records),all_scenes=group(summary),
            per_scene={s:group([x for x in summary if x['scene']==s]) for s in scenes},
            rounds_by_pass_count=dict(Counter(r['passed'] for r in records)),camera=count,
            by_condition={},archives=hashes)
for key,cutpoints in dict(pace=[.5,.6],rough=[22,32],delay=[.15,.2,.25,.3],light=[.9,1.1],noise=[.012,.019]).items():
    limits=[0,*cutpoints,math.inf]
    report['by_condition'][key]={f'[{lo},{hi})':group([x for x in summary if lo<=x[key]<hi]) for lo,hi in zip(limits,limits[1:])}
assert count['frames']==n*755
if n==100:
    assert len(csvrows)==500
    with (root/'verified.csv').open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
    (root/'audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(n,'rounds,',count['frames'],'images, passed all',report['passed_all'],group(summary))
for s in scenes: print(s, report['per_scene'][s])
for key,values in report['by_condition'].items():
    print(key,[(k,v['passed'],v['n']) for k,v in values.items() if v])

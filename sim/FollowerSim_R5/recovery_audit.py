"""Verify complete Monte Carlo archives without relying on UI or last-frame numbers."""
import csv, gzip, json, math, statistics, sys, hashlib
from collections import Counter
from pathlib import Path

import recovery_run as compare
root=compare.m.BASE
ref=compare.OLD
prior=json.loads((ref/'audit.json').read_bytes())
assert compare.m.digest(ref/'audit.json')=='e040e5a9aba6aa11867946caee1c5da7fbff67ba83f0712b1376df30e6639e4a'
assert compare.m.digest(ref/'manifest.json')=='6ed5a211bf77adf1a21b0360c9f58b5798c441697f98135350c1ac5dd375e6ee'
cfg=json.loads((root/'manifest.json').read_bytes())
assert compare.manifest()==cfg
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
def tracking_metrics(fs):
    episodes=0
    ended=0
    accurate=0
    duration=0
    lost=False
    errors=[]
    for k,f in enumerate(fs):
        dx=f[9]-f[1]
        dy=f[10]-f[2]
        c,s=math.cos(f[8]),math.sin(f[8])
        bearing=math.atan2(dy*c-dx*s,dx*c+dy*s-.226)
        assert abs(math.remainder(bearing-f[15],2*math.pi))<1e-5
        if f[32]:
            errors.append(abs(f[23]-f[13]))
        if f[24]=='LOST':
            episodes+=not lost
            lost=True
            duration+=int(k<600)
        elif lost and f[32]:
            ended+=1
            accurate+=int(abs(f[23]-f[13])<=.2)
            lost=False
    return dict(lost_s=duration/20,episodes=episodes,recovered=ended,close_recovery=accurate,
                peak_deg=math.degrees(max(abs(f[15]) for f in fs)),
                off_axis_s=sum(abs(f[15])>math.radians(35) for f in fs[:-1])/20,
                too_far_s=sum(x[13]>1.500000001 for x in fs[:-1])/20,
                too_close_s=sum(x[13]<.899999999 for x in fs[:-1])/20,
                updates=len(errors),range_outliers=sum(x>.2 for x in errors))
track=[]
raw_reference=json.loads((ref/'summary.json').read_bytes())
for i,rec in enumerate(records):
    file=root/f'{i+1:03}.json.gz'
    raw=file.read_bytes()
    hashes[file.name]=hashlib.sha256(raw).hexdigest()
    r=json.loads(gzip.decompress(raw))
    old_blob=(ref/file.name).read_bytes()
    assert hashlib.sha256(old_blob).hexdigest()==prior['archives'][file.name]
    old=json.loads(gzip.decompress(old_blob))
    assert old['summary']==raw_reference[i]
    assert r['summary']==rec and rec['condition']==cfg['plan'][i]
    assert rec['passed']==sum(x['passed'] for x in rec['scores'].values())
    for j,s in enumerate(scenes):
        scores=rec['scores'][s]
        rows=r['frames'][s]
        detections=r['detections'][s]
        assert len(rows)==601 and len(detections)==scores['images']==151
        assert len({d[0] for d in detections})>10
        assert scores['adaptive_calls']>0
        assert rows[0][:14]==old['frames'][s][0][:14]
        count['matching_initial_images']+=int(detections[0][0]==old['detections'][s][0][0])
        count['matching_initial_detections']+=int(detections[0][1:]==old['detections'][s][0][1:])
        count['matching_initial_scans']+=int(rows[0][35]==old['frames'][s][0][35])
        one,two=detections[0],old['detections'][s][0]
        count['matching_initial_centroids']+=int(one[2]==two[2])
        count['matching_initial_box_coordinates']+=int([b[:4] for b in one[1]]==[b[:4] for b in two[1]])
        for a,b in zip(one[1],two[1]):
            count['max_initial_conf_delta_thousandths']=max(count['max_initial_conf_delta_thousandths'],abs(a[4]-b[4]))
        pair=dict(round=i+1,scene=s,rough=rec['condition']['rough'])
        for label,fs,score in (('before',old['frames'][s],compare.baseline[i]['scores'][s]),('after',rows,scores)):
            metrics=tracking_metrics(fs)
            assert abs(metrics['lost_s']-score['lost_s'])<1e-6
            pair.update({label+'_'+k:v for k,v in metrics.items()})
        for key in ('peak_deg','off_axis_s'):
            assert abs(pair['after_'+key]-scores[key])<1e-6
        st=scores['steering']
        assert st['calls']>0 and all(0<=st[k]<=st['calls'] for k in ('matched','turn','slower'))
        for k,v in st.items():count['steer_'+k]+=v
        assert 0<=st['trim']+st['restore']<=st['slower']
        tr=scores['tracking']
        assert tr.get('confirmed_after_timeout',0)<=tr.get('hold',0)
        for key in ('hold','confirmed_after_timeout','expired','reacquired'):
            count['track_'+key]+=tr.get(key,0)
        track.append(pair)
        assert scores['tracking']['lock']>=1
        gaps=[]
        for k,f in enumerate(rows):
            assert len(f)==36 and abs(k/20-f[0])<1e-6
            assert f[9:13]==old['frames'][s][k][9:13], (i,s,k,'walker motion')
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
def compare_pairs():
    pairs=[(a['scores'][s],b['scores'][s]) for a,b in zip(compare.baseline,records) for s in scenes]
    deltas=[b['passed']-a['passed'] for a,b in zip(compare.baseline,records)]
    import random
    rng=random.Random(20261218)
    sampled=sorted(sum(rng.choices(deltas,k=n))*20/n for _ in range(10000))
    return dict(gained=sum(b['passed'] and not a['passed'] for a,b in pairs),
                regressed=sum(a['passed'] and not b['passed'] for a,b in pairs),
                lower_rmse=sum(b['rmse']<a['rmse'] for a,b in pairs),
                delta_pp=20*sum(deltas)/n,
                paired_round_bootstrap_95_pp=[sampled[249],sampled[9749]])
report['paired']=compare_pairs()
report['failed_with_lost']=sum(not x['passed'] and x['lost_s']>0 for x in summary)
report['regressions']=[dict(round=r['round'],scene=r['scene'],lost_s=r['lost_s'],rmse=r['rmse'])
                       for r in summary if not r['passed'] and compare.baseline[r['round']-1]['scores'][r['scene']]['passed']]
report['tracking']={key:{k:round(sum(z[k] for z in track if z['rough']>=cut),3)
    for k in track[0] if '_' in k and not k.endswith('peak_deg')} for key,cut in [('all',0),('rough32',32)]}
report['bearing']={}
for tag in ('before','after'):
    values=[z[tag+'_peak_deg'] for z in track]
    report['bearing'][tag]=dict(median_peak_deg=statistics.median(values),
        max_peak_deg=max(values), over35=sum(v>35 for v in values))
print(report['bearing'])
print(report['paired'],count)
print(report['tracking'])
if n==100:
    with (root/'episodes.csv').open('w',encoding='utf-8-sig',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(track[0]))
        w.writeheader()
        w.writerows(track)
    (root/'paired.csv').write_bytes(compare.paired(records))
    assert len(csvrows)==500
    with (root/'verified.csv').open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
    (root/'audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(n,'rounds,',count['frames'],'images, passed all',report['passed_all'],group(summary))
for s in scenes: print(s, report['per_scene'][s])
for key,values in report['by_condition'].items():
    print(key,[(k,v['passed'],v['n']) for k,v in values.items() if v])

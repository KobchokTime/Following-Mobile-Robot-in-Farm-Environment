"""Independent re-scoring of FollowerSim R5 five-scene camera runs."""
import json, math, gzip, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCENES = ['slalom','straight','stop','bend','loss']

def score(record, baseline=False):
    assert record['full'] is True and record['scenes']==SCENES
    assert all(record['goals'][k]==v for k,v in dict(gap=1.2,tol=.30,band=85,rmse=.26).items())
    p=record['result']['p']
    for k,v in dict(pace=.55,gap=1.2,delay=.2,rough=26,mass=16,noise=.01,grip=.85,accel=1.,spring=3600,damping=145).items():
        assert p[k]==v,(k,p[k])
    scores={}
    for scene in SCENES:
        a=record['frames'][scene]
        assert len(a)==601
        for j,f in enumerate(a):
            assert abs(f[0]-j/20)<1e-7 and len(f)==36
            x=f[9]-f[1]-.226*math.cos(f[8])
            y=f[10]-f[2]-.226*math.sin(f[8])
            assert abs(f[13]-(math.hypot(x,y)-.2))<.000004
            if j%2==0: assert isinstance(f[35],list)
        if not baseline:
            obs=record['detections'][scene]
            assert len(obs)==151 and len(set(z['sha256'] for z in obs))>60
            for z,f in zip(obs,a[::4]):
                assert len(z['sha256'])==64 and abs(z['t']-f[0])<1e-6
                masked=scene=='loss' and 10<=f[0]<14
                assert f[34]==([] if masked else z['boxes'])
                assert bool(f[22])==(bool(z['centroids']) and not masked)
        err=[abs(f[13]-1.2) for f in a]
        rms=math.sqrt(sum(e**2 for e in err)/601)
        coverage=100*sum(e<=.300000001 for e in err)/601
        contact=any(f[13]<=.034 or f[24]=='CONTACT' for f in a)
        fusion=sum(f[32] for f in a)
        ok=rms<=.26 and coverage>=85 and not contact and fusion>0
        actual=record['result']['results'][scene]
        assert abs(coverage-actual['coverage'])<1e-7 and abs(rms-actual['rmse'])<1e-7
        assert actual['passed']==ok and actual['contact']==contact
        scores[scene]=dict(rmse=rms,coverage=coverage,passed=ok,contact=contact,
                           hits=sum(f[22] for f in a[::4]),fused_frames=fusion,
                           lost_state_s=.05*sum(f[24]=='LOST' for f in a[:-1]),
                           min_gap=min(f[13] for f in a),max_gap=max(f[13] for f in a))
        if scene=='loss':
            dropout=a[200:280]
            assert not any(f[22] for f in dropout)
            scores[scene]['gap_during_dropout']=[min(f[13] for f in dropout),max(f[13] for f in dropout)]
            scores[scene]['fusion_frames_during_dropout']=sum(f[32] for f in dropout)
    assert record['result']['passed']==sum(s['passed'] for s in scores.values())
    return scores

def audit():
    original=json.loads((ROOT/'yolo-baseline.json').read_bytes())['runs'][0]
    report={'baseline':score(original,True),'runs':[]}
    for file in sorted((ROOT/'experiments').glob('*/round-*.json.gz'),key=lambda p:p.stat().st_mtime):
        r=json.loads(gzip.decompress(file.read_bytes()))
        if r['scenes']!=SCENES or any(r['goals'][k]!=original['goals'][k] for k in ('gap','tol','band','rmse')): continue
        s=score(r)
        entry=dict(file=file.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                   p=r['result']['p'],sync=r['result']['sync'],conf=r['result']['conf'],goals=r['goals'],
                   seed=r['seed'],passed=r['result']['passed'],scores=s)
        report['runs'].append(entry)
        print(entry['file'],entry['passed'],[(k,round(v['rmse'],4),round(v['coverage'],1),v['hits'],round(v['lost_state_s'],2)) for k,v in s.items()])
    (ROOT/'yolo-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

if __name__=='__main__': audit()

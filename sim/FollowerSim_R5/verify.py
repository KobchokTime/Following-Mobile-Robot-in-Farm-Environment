"""Offline benchmark via the local R5 API. Use with a dedicated server."""
from urllib.request import Request,urlopen
import json

def post(path,obj):
    req=Request('http://127.0.0.1:8896/'+path,data=json.dumps(obj).encode(),headers={'Content-Type':'application/json'})
    with urlopen(req,timeout=60) as r: return json.load(r)

def test(extra=False):
    req=dict(scenes=['slalom','straight','stop','bend'],goals=dict(gap=1.2,tol=.30,rmse=.26,band=85,rounds=6),full=False)
    if extra:
        req['scenes'].append('loss')
        req['goals']['rounds']=2
    results=[]
    run=post('start',req)
    for n in range(1,req['goals']['rounds']+1):
        i=0
        while i<601:
            step=post('step',dict(token=run['token'],round=n,index=i))
            for s in req['scenes']:
                rows=step['updates'][s]['rows']
                assert len(rows)==step['index']-i and len(rows[0])==36
                assert rows[0][0]==round(i*.05,2)
            i=step['index']
        r=step['result']
        results.append(r)
        print(n,r['passed'],r['worst'],r['coverage'],flush=True)
        if step['complete']: break
        run=step['next']
    assert step['complete'] and n==2 and r['passed']==4 and results[0]['passed']==0
    if extra:
        loss=r['results']['loss']
        assert not loss['passed'] and loss['lost']==4 and 'rmse' in loss['reasons']
    return dict(request=req,results=results)

if __name__=='__main__':
    from pathlib import Path
    report=dict(engine='FollowerSim R4',source='simulated centroid + LiDAR',seed=42,default=test(),stress=test(True))
    Path(__file__).with_name('benchmark.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

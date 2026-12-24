"""Paired MC. Archived C, fresh closed-loop D. Keep both source archives immutable."""
import sys,webbrowser,gzip,json,io,csv
from unittest.mock import patch
import crowd as c
import identity_run as prev
import identity_d as ic
m=c.m
HERE=c.HERE
OUT=HERE/'identityCD100'
m.BASE=OUT
m.PORT=8909
m.URL='http://127.0.0.1:8909'
prior=c.h.read(prev.OUT/'summary.json')
def protocol():
    base=prev.protocol()
    audit=c.h.read(prev.OUT/'audit.json')
    assert base==c.h.read(prev.OUT/'manifest.json')
    assert len(prior)==len(audit['hashes'])==100
    for name,d in audit['files'].items():assert m.digest(prev.OUT/name)==d
    for i,row in enumerate(prior,1):
        assert row['condition']==base['plan'][i-1]
        assert m.digest(prev.OUT/f'{i:03}.json.gz')==audit['hashes'][str(i)]
    files=['identity_d.py','trajectory_run.py']
    return dict(base,variant='D occlusion trajectory memory',c_audit=m.digest(prev.OUT/'audit.json'),
                d_files={f:m.digest(HERE/f) for f in files},sources=['archived C','fresh D'])

def init(scene,cond):
    global trace
    trace=[]
    with patch.object(c.h.recovery,'attach',ic.attach):
        return c.init(scene,cond)
def step(idx,jpg):
    detect=m.detector.detect
    def observe(image,stamp):
        boxes,pts=detect(image,stamp)
        track=c.tracker
        track.features=track.visual.extract(image,boxes,stamp)
        track.stats['images']+=1
        track.stats['embeddings']+=sum(f[2] is not None for f in track.features)
        trace.append([f[1] for f in track.features])
        return boxes,pts
    with patch.object(m.detector,'detect',observe):z=c.step(idx,jpg)
    for j,row in enumerate(z['rows'],idx):row.append(c.tracker.trace[j//2][1])
    z.update(ids=trace[-1],mode=c.tracker.trace[-1][1],byte=c.tracker.byte)
    if 'stats' in z:
        assert len(trace)==151 and len(c.tracker.trace)==301
        for d,ids in zip(z['detections'],trace):d.append(ids)
        z['stats']['d_trace']=c.tracker.trace
        z['stats']['d_events']=c.tracker.logs
    return z
def save(rows):
    plain=[dict(row,scores={s:{k:v for k,v in z.items() if k not in ('d_trace','d_events')} for s,z in row['scores'].items()}) for row in rows]
    m.atomic(OUT/'summary.json',m.encode(plain))
    buf=io.StringIO()
    w=csv.writer(buf)
    fields=c.FIELDS+['reasons']
    w.writerow([*c.plan()[0],'scene',*[arm+'_'+k for arm in 'CD' for k in fields]])
    for a,b in zip(prior,plain):
        assert a['condition']==b['condition']
        for s in c.SCENES:
            w.writerow([*b['condition'].values(),s,*[v['scores'][s][k] if k!='reasons' else '+'.join(v['scores'][s][k]) for v in (a,b) for k in fields]])
    m.atomic(OUT/'results.csv',buf.getvalue().encode('utf-8-sig'))
def mini(root,i):
    rec=json.loads(gzip.decompress((root/f'{i:03}.json.gz').read_bytes()))
    result={}
    for s in c.SCENES:
        trace=rec['summary']['scores'][s]['d_trace' if root==OUT else 'c_trace']
        result[s]=[c.mini(f)+[trace[j//2][1]] for j,f in enumerate(rec['frames'][s])]
    return result
def light(row):
    return {s:[z['passed'],z['switches'],z['correct_pct'],z['lost_s'],z['wrong_s'],z['reasons'],z['rmse']] for s,z in row['scores'].items()}
class Run(m.Run):
    def view(self,all_rows=False):
        z=super().view(False)
        if all_rows:z.update(series=self.series,history=[light(r) for r in self.history])
        return z
    def step(self,*args):
        z=super().step(*args)
        if 'last' in z:z['last']=light(z['last'])
        return z
class API(c.API):
    def do_GET(self):
        if self.headers.get('Host')!=m.URL[7:]:return self.send_error(403)
        name=m.urlsplit(self.path).path[1:] or 'trajectory.html'
        if name in ('trajectory.html','trajectory.js'):
            return self.reply((HERE/name).read_bytes(),'text/javascript' if name.endswith('js') else 'text/html; charset=utf-8')
        if name=='base':return self.reply(dict(C=[light(r) for r in prior],plan=c.plan()))
        if name.startswith(('c/','d/')) and name[2:].isdigit():
            i=int(name[2:])
            if 1<=i<=(100 if name[0]=='c' else len(m.run.history)):
                return self.reply(mini(prev.OUT if name[0]=='c' else OUT,i))
        if name in ('crowd.html','crowd.js') or name.startswith('round/'):return self.send_error(404)
        return super().do_GET()
def main():
    cfg=protocol()
    try:server=m.ThreadingHTTPServer(('127.0.0.1',m.PORT),API)
    except OSError:
        from urllib.request import urlopen
        if '--open' not in sys.argv:raise
        assert json.load(urlopen(m.URL+'/manifest.json',timeout=10))==cfg
        return webbrowser.open(m.URL)
    m.ORDER=c.SCENES
    m.manifest=lambda:cfg
    m.initialize=init;m.advance=step;m.save_summary=save
    m.run=Run()
    print(m.URL,len(m.run.history),flush=True)
    if '--open' in sys.argv:webbrowser.open(m.URL)
    try:server.serve_forever()
    finally:
        for worker in m.run.pools.values():worker.shutdown()
        server.server_close()
if __name__=='__main__':main()



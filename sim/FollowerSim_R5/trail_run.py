"""O trial runner alongside archived matched N and H+P. Local simulation only."""
import hashlib
from matched_run import r as matched
import sys,webbrowser,gzip,json,io,csv
from unittest.mock import patch
import crowd as c
import escape_run as prev
import planner_o as planner
import identity_l as ic
m=c.m
HERE=c.HERE
OUT=HERE/'identityPNO100'
m.BASE=OUT
m.PORT=8927
m.URL='http://127.0.0.1:8927'
ref=prev.prior
prior=c.h.read(matched.OUT/'summary.json')

def protocol():
    base=matched.protocol()
    audit=c.h.read(matched.OUT/'audit.json')
    assert base==c.h.read(matched.OUT/'manifest.json')
    assert len(ref)==len(prior)==len(audit['hashes'])==100
    for name,d in audit['files'].items():assert m.digest(matched.OUT/name)==d
    for i,row in enumerate(prior,1):
        assert row['condition']==base['plan'][i-1]==ref[i-1]['condition']
        assert m.digest(matched.OUT/f'{i:03}.json.gz')==audit['hashes'][str(i)]
    files=['planner_o.py','trail_run.py','identity_d.py','planner_h.py']
    return dict(base,variant='O on H+P, measured breadcrumbs / occlusion association / trajectory optimization',
                matched_audit=m.digest(matched.OUT/'audit.json'),o_files={f:m.digest(HERE/f) for f in files},
                sources=['archived P','matched N','fresh O'])

def init(scene,cond):
    global trace
    trace=[]
    with patch.object(c.h.recovery,'attach',ic.attach):
        data=c.init(scene,cond)
    c.tracker.planner=planner.LocalPlan(c.tracker,c.steer)
    return data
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
    for j,row in enumerate(z['rows'],idx):
        row.append(c.tracker.trace[j//2][1])
        row.append(next((v[1] for v in reversed(c.tracker.planner.log[-3:]) if v[0]==(j//2)/10),''))
        if j%4==0:row.append(c.tracker.planner.hud[j//4])
    z.update(ids=trace[-1],mode=c.tracker.trace[-1][1],byte=c.tracker.byte)
    if 'stats' in z:
        assert len(trace)==151 and len(c.tracker.trace)==301
        for d,ids in zip(z['detections'],trace):d.append(ids)
        z['stats']['hold_s']=sum(f[24]=='HOLD' for f in z['frames'][:-1])/20
        z['stats']['far_hold_s']=sum(f[24]=='HOLD' and f[13]>1.500000001 for f in z['frames'][:-1])/20
        z['stats']['l_trace']=c.tracker.trace
        z['stats']['l_events']=c.tracker.logs
        z['stats']['l_decisions']=c.tracker.planner.decisions
        z['stats']['l_hud']=[c.tracker.planner.hud[i] for i in range(151)]
        z['stats']['plan_log']=c.tracker.planner.log
        z['stats']['plan_counts']=dict(c.tracker.planner.stats)
        measures=prev.prev.metrics(z['stats'],z['frames'])
        for k in ('past','stalled','peak_s','min_gap_m'):z['stats'][k]=measures[k]
    return z
def save(rows):
    plain=[dict(row,scores={s:{k:v for k,v in z.items() if k not in ('l_trace','l_events','l_hud','plan_log','l_decisions')} for s,z in row['scores'].items()}) for row in rows]
    m.atomic(OUT/'summary.json',m.encode(plain))
    buf=io.StringIO()
    w=csv.writer(buf)
    fields=c.FIELDS+['hold_s','far_hold_s','past','stalled','peak_s','min_gap_m','reasons']
    w.writerow([*c.plan()[0],'scene',*[arm+'_'+k for arm in 'PNO' for k in fields]])
    for h,a,b in zip(ref,prior,plain):
        assert h['condition']==a['condition']==b['condition']
        for s in c.SCENES:
            w.writerow([*b['condition'].values(),s,*[v['scores'][s][k] if k!='reasons' else '+'.join(v['scores'][s][k]) for v in (h,a,b) for k in fields]])
    m.atomic(OUT/'results.csv',buf.getvalue().encode('utf-8-sig'))
def raw(root,i):
    return prev.raw(root,i)
def mini(root,i):
    return prev.prev.compact(raw(root,i))
def light(row):
    return {s:[z['passed'],z['switches'],z['correct_pct'],z['lost_s'],z['wrong_s'],z['reasons'],z['rmse'],z['hold_s'],z['far_hold_s'],z['coverage'],z['overlap'],z['past'],z['stalled']] for s,z in row['scores'].items()}
class Run(m.Run):
    def view(self,all_rows=False):
        z=super().view(False)
        if all_rows:z.update(series=self.series,history=[light(r) for r in self.history])
        return z
    def step(self,num,idx,images):
        if self.cond and self.cond['round']==num and self.idx==idx and not self.paused and not self.error:
            if idx==0:self.expected=raw(matched.OUT,num)['detections']
            for scene in c.SCENES:
                if idx and scene=='tree':continue
                if hashlib.sha256(images[scene]).hexdigest()!=self.expected[scene][idx//4][0]:
                    print('camera mismatch',num,idx,scene,flush=True)
                    self.reset()
                    return dict(error=f'Camera mismatch #{num} / {idx} {scene}. Reload renderer.')
        z=super().step(num,idx,images)
        if 'last' in z:z['last']=light(z['last'])
        return z
class API(c.API):
    def do_GET(self):
        if self.headers.get('Host')!=m.URL[7:]:return self.send_error(403)
        name=m.urlsplit(self.path).path[1:] or 'trail.html'
        if name in ('trail.html','trail.js'):
            return self.reply((HERE/name).read_bytes(),'text/javascript' if name.endswith('js') else 'text/html; charset=utf-8')
        if name=='base':return self.reply(dict(P=[light(r) for r in ref],N=[light(r) for r in prior],plan=c.plan()))
        if name.startswith(('p/','n/','o/')) and name[2:].isdigit():
            i=int(name[2:])
            if 1<=i<=(100 if name[0]!='o' else len(m.run.history)):
                return self.reply(mini({'p':prev.prev.OUT,'n':matched.OUT,'o':OUT}[name[0]],i))
        if name in ('crowd.html','crowd.js') or name.startswith('round/'):return self.send_error(404)
        return super().do_GET()
def main():
    cfg=protocol()
    class SingleServer(m.ThreadingHTTPServer):
        allow_reuse_address=False
        allow_reuse_port=False
    try:server=SingleServer(('127.0.0.1',m.PORT),API)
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








"""Paired L factorial study. One process per scene, six isolated trials per process."""
import sys,webbrowser,gzip,json,io,csv,time,struct,traceback
from unittest.mock import patch
import memory_run as ref
from memory_run import c,m,HERE
from l_variants import ARMS,TrialPlan,BaselineScore
from memory_audit import clearance
HROOT=ref.prev.prev.OUT
ALL=('H',)+ARMS+('L',)
OUT=HERE/'L_ablation100'
m.BASE=OUT
m.PORT=8920
m.URL='http://127.0.0.1:8920'
SC=c.SCENES
SLOTS='t obs tracker steer guests tree travel records ev last scene'.split()
prior=c.h.read(ref.OUT/'summary.json')
def protocol():
    base=ref.protocol()
    assert base==c.h.read(ref.OUT/'manifest.json')
    audit=c.h.read(ref.OUT/'audit.json')
    assert len(prior)==len(audit['hashes'])==100
    for k,v in audit['files'].items():assert m.digest(ref.OUT/k)==v
    for i,row in enumerate(prior,1):
        assert row['condition']==base['plan'][i-1]
        assert m.digest(ref.OUT/f'{i:03}.json.gz')==audit['hashes'][str(i)]
    return dict(base,variant='L matched 2x2x2',features=dict(V='visibility',P='path memory',R='occlusion recovery'),sources=['H archived',*ARMS,'L archived'],
        l_audit=m.digest(ref.OUT/'audit.json'),study_files={k:m.digest(HERE/k) for k in ('l_variants.py','l_study.py')})

def init(scene,cond):
    global slots,base_track
    slots={};result={}
    for arm in ARMS:
        with patch.object(ref.planner,'LocalPlan',lambda t,s:TrialPlan(t,s,arm)):
            result[arm]=ref.init(scene,cond)
        from ultralytics.trackers.basetrack import BaseTrack
        base_track=BaseTrack
        slots[arm]=({k:getattr(c,k) for k in SLOTS},ref.trace,BaseTrack._count)
    assert len({id(v[0]['t'].bus) for v in slots.values()})==len(ARMS)
    return result

def step(idx,images):
    # The legacy simulator keeps the active trial in module globals. Swap
    # its entire scene, fusion, callback, RNG and ByteTrack state at each tick.
    result={}
    for arm,image in zip(ARMS,images):
        values,trace,count=slots[arm]
        vars(c).update(values)
        m.b.trial=c.t
        ref.trace=trace
        base_track._count=count
        assert c.tracker.planner.arm==arm and c.t.i==idx
        assert isinstance(c.tracker.mem,BaselineScore)==('R' not in arm)
        z=ref.step(idx,image)
        if 'stats' in z:z['stats']['enabled']=arm
        slots[arm]=({k:getattr(c,k) for k in SLOTS},ref.trace,base_track._count)
        result[arm]=z
    return result

def read(root,i):
    with gzip.open(root/f'{i:03}.json.gz') as f:return json.load(f)
def compact(rec):
    out={}
    for s,fs in rec['frames'].items():
        z=rec['summary']['scores'][s]
        modes={p[0]:p[1] for p in z['plan_log']}
        out[s]=[c.mini(f)+[z.get('l_trace',z.get('h_trace'))[j//2][1],modes.get((j//2)/10,'')] for j,f in enumerate(fs)]
        for f,h in zip(out[s][::4],z.get('l_hud',[])):f.append(h)
    return out

def metrics(z,fs):
    out={k:z[k] for k in c.FIELDS+['reasons']}
    out['hold_s']=sum(f[24]=='HOLD' for f in fs[:-1])/20
    out['far_hold_s']=sum(f[24]=='HOLD' and f[13]>1.500000001 for f in fs[:-1])/20
    is_tree=fs[0][37] is not None
    out.update(stalled=False,past=False,peak_s=0.,min_gap_m=None)
    if is_tree:
        acts={q[0]:q[1] for q in z.get('l_decisions',z.get('h_decisions'))}
        peak=run=0
        for j,f in enumerate(fs[:-1]):
            stopped=f[13]>1.5 and f[24]=='HOLD' and clearance(f)<=.30 and acts.get((j//2)/10)=='blocked'
            run=run+1 if stopped else 0
            peak=max(peak,run)
        out.update(stalled=peak>=20,past=fs[-1][1]>fs[0][37][0]+.55,peak_s=peak/20,min_gap_m=min(map(clearance,fs)))
    return out
def summary(rec):
    return {s:metrics(rec['summary']['scores'][s],fs) for s,fs in rec['frames'].items()}
def table(rows):
    buf=io.StringIO()
    w=csv.writer(buf)
    fields=c.FIELDS+['hold_s','far_hold_s','past','stalled','peak_s','min_gap_m','reasons']
    w.writerow([*c.plan()[0],'scene',*[a+'_'+k for a in ALL for k in fields]])
    for i,row in enumerate(rows):
        for s in SC:
            w.writerow([*c.plan()[i].values(),s,*[row[a][s][k] if k!='reasons' else '+'.join(row[a][s][k]) for a in ALL for k in fields]])
    return buf.getvalue().encode('utf-8-sig')
def save(rows):
    m.atomic(OUT/'summary.json',m.encode(rows))
    m.atomic(OUT/'results.csv',table(rows))

class Run(m.Run):
    def __init__(self,cfg):
        OUT.mkdir(exist_ok=True)
        self.cfg=cfg
        path=OUT/'manifest.json'
        if path.exists():assert c.h.read(path)==cfg
        else:m.atomic(path,m.encode(cfg))
        self.history=[]
        for i in range(1,101):
            if not (OUT/f'{i:03}.json.gz').exists():break
            pack=read(OUT,i)
            assert pack['condition']==cfg['plan'][i-1]
            self.history.append(pack['metrics'])
        save(self.history)
        self.pools={s:m.ProcessPoolExecutor(max_workers=1) for s in SC}
        self.paused=False;self.error=''
        self.reset()
    def reset(self):
        super().reset()
        self.series={a:{s:[] for s in SC} for a in ARMS}
    def step(self,num,idx,images):
        if not self.cond or self.paused or self.error or self.cond['round']!=num or self.idx!=idx:return dict(resync=True)
        started=time.monotonic()
        data=self.submit(step,{s:(idx,images[s]) for s in SC})
        self.idx=min(idx+4,601)
        self.data=data
        for a in ARMS:
            for s in SC:self.series[a][s].extend(data[s][a]['rows'])
        self.seconds+=time.monotonic()-started
        if self.idx<601:return self.view()
        base=read(ref.OUT,num)
        assert base['summary']['condition']==self.cond
        h=read(HROOT,num)
        assert h['summary']['condition']==self.cond
        recs={};result={'H':summary(h),'L':summary(base)}
        for a in ARMS:
            scores={s:data[s][a].pop('stats') for s in SC}
            record=dict(summary=dict(condition=self.cond,scores=scores,passed=sum(z['passed'] for z in scores.values())),
                frames={s:data[s][a].pop('frames') for s in SC},detections={s:data[s][a].pop('detections') for s in SC})
            for s in SC:
                assert base['frames'][s][0][35]==record['frames'][s][0][35], 'initial scan mismatch'
                assert base['detections'][s][0]==record['detections'][s][0], 'initial camera mismatch'
            recs[a]=record
            result[a]=summary(record)
        pack=dict(condition=self.cond,metrics=result,records=recs)
        m.atomic(OUT/f'{num:03}.json.gz',gzip.compress(m.encode(pack),compresslevel=2))
        self.history.append(result)
        save(self.history)
        print(num,*[sum(result[a][s]['passed'] for s in SC) for a in ALL],flush=True)
        self.reset()
        self.start()
        return dict(self.view(),last=result,tail=data)

class API(c.API):
    def do_GET(self):
        if self.headers.get('Host')!=m.URL[7:]:return self.send_error(403)
        name=m.urlsplit(self.path).path[1:] or 'l_study.html'
        if name in ('l_study.html','l_study.js'):
            return self.reply((HERE/name).read_bytes(),'text/javascript' if name.endswith('js') else 'text/html; charset=utf-8')
        if name=='plan':return self.reply(c.plan())
        key,_,i=name.partition('/')
        if key in ('base','review') and i.isdigit() and 1<=int(i)<=100:
            i=int(i)
            g=dict(H=compact(read(HROOT,i)),L=compact(read(ref.OUT,i)))
            if key=='base':return self.reply(g)
            if i<=len(m.run.history):
                recs=read(OUT,i)['records']
                return self.reply(dict(**g,**{a:compact(recs[a]) for a in ARMS}))
        if name.startswith('round/'):return self.send_error(404)
        return super().do_GET()
    def do_POST(self):
        if self.path!='/step':return super().do_POST()
        if self.headers.get('Host')!=m.URL[7:] or self.headers.get('Origin')!=m.URL or self.headers.get('Content-Type')!='application/octet-stream':return self.send_error(403)
        n=int(self.headers.get('Content-Length','0'))
        if not 80<n<12000000:return self.send_error(400)
        raw=self.rfile.read(n)
        num,idx,*sizes=struct.unpack_from('<20I',raw)
        if sum(sizes)+80!=n:return self.send_error(400)
        images={s:[] for s in SC};offset=80
        for j,k in enumerate(sizes):
            frame=raw[offset:offset+k];offset+=k
            if k<1000 or not frame.startswith(b'\xff\xd8'):return self.send_error(400)
            images[SC[j%3]].append(frame)
        with m.lock:
            try:res=m.run.step(num,idx,images)
            except Exception as e:
                traceback.print_exc()
                m.run.error=str(e)[:200] or type(e).__name__
                return self.reply(dict(error=m.run.error),status=400)
        self.reply(res)

def main():
    cfg=protocol()
    try:server=m.ThreadingHTTPServer(('127.0.0.1',m.PORT),API)
    except OSError:
        from urllib.request import urlopen
        assert json.load(urlopen(m.URL+'/manifest.json',timeout=10))==cfg
        if '--open' in sys.argv:webbrowser.open(m.URL)
        return
    m.ORDER=SC;m.initialize=init
    m.run=Run(cfg)
    print(m.URL,len(m.run.history),flush=True)
    if '--open' in sys.argv:webbrowser.open(m.URL)
    try:server.serve_forever()
    finally:
        for worker in m.run.pools.values():worker.shutdown()
        server.server_close()
if __name__=='__main__':main()



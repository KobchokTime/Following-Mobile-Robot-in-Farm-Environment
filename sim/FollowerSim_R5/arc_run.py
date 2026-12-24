"""Local paired replay. Original YOLO detections, re-rendered crops, original physics."""
import sys,time,struct,gzip,json,hashlib,webbrowser,traceback
from unittest.mock import patch
import trail_run as r,planner_n,arc_trace
from trail_audit import clearance
from l_variants import TrialPlan
from trail_run import m,c,HERE
ROOTS={'P':r.prev.prev.OUT,'N':r.matched.OUT,'O':r.OUT}
OUT=HERE/'arc_diagnostics'
m.PORT=8929
m.BASE=OUT
m.URL='http://127.0.0.1:8929'
m.ORDER=list(ROOTS)
def init(a,cond):
    global archive,diag,identical
    archive=r.raw(ROOTS[a],cond['round'])
    identical=0
    assert archive['summary']['condition']==cond
    cls={'P':lambda t,s:TrialPlan(t,s,'P'),'N':planner_n.LocalPlan,'O':r.planner.LocalPlan}[a]
    with patch.object(r.planner,'LocalPlan',cls):
        start=r.init('tree',cond)
    diag=arc_trace.trace(c.tracker.planner)
    return start

def step(idx,jpg):
    global identical
    sha,b,p,ids=archive['detections']['tree'][idx//4]
    identical+=int(hashlib.sha256(jpg).hexdigest()==sha)
    if idx==0 and m.detector.model.model.predictor is None:
        m.detector.detect(jpg,0.)
    with patch.object(m.detector,'detect',lambda image,stamp:(b,p)):
        z=r.step(idx,jpg)
    ref=archive['frames']['tree']
    rows=[]
    for j in range(idx,c.t.i):
        f=c.t.frames[j]
        if f!=ref[j] and json.loads(m.encode(f))!=ref[j]:
            diff=[k for k,(x,y) in enumerate(zip(f,ref[j])) if x!=y]
            raise ValueError(f'Frame mismatch {j} fields {diff} JPEG matched {identical} {f[16:18]} vs {ref[j][16:18]}')
        if j%2:continue
        h=diag.get(j//2,{})
        h.update(t=f[0],gap=f[13],state=f[24],id=f[39],tracking=c.tracker.trace[j//2][1],
                 pose=[f[1],f[2],f[8]],target=f[9:11],guest=f[36],tree=f[37],clear=round(clearance(f),6),
                 speed=f[14],cmd=f[16:18],hud=c.tracker.planner.hud[j//4])
        rows.append(h)
    data={k:z[k] for k in ('pose','travel','tree','guest') if k in z}
    if 'stats' in z:
        old=archive['summary']['scores']['tree']
        for k in ('plan_log','l_decisions','l_trace','l_hud','plan_counts'):
            assert old[k]==json.loads(m.encode(z['stats'][k])),k
        count=sum(len(q['opts']) for q in diag.values())
        assert count==old['plan_counts'].get('predictions',0)
        data.update(count=count,matched=identical)
    return dict(data,rows=rows)
class Run(m.Run):
    def __init__(self):
        self.cfg=c.plan()
        OUT.mkdir(exist_ok=True)
        self.events=c.h.read(r.OUT/'audit.json')['tree_events']
        self.history=[]
        self.pools={s:m.ProcessPoolExecutor(max_workers=1) for s in m.ORDER}
        self.paused=False
        self.error=''
        self.queue=list(dict.fromkeys([57,34,74]+[j for j,e in enumerate(self.events,1) if any(e[a]['stalled'] for a in ROOTS)]+list(range(1,101))))
        self.missing={}
        for j in self.queue:
            if not (OUT/f'{j:03}.json.gz').exists():continue
            self.history.append(json.loads(gzip.decompress((OUT/f'{j:03}.json.gz').read_bytes()))['summary'])
        self.reset()
    def reset(self):
        self.data={}; self.idx=0; self.seconds=0.; self.series={a:[] for a in ROOTS}
        seen={z['num'] for z in self.history}|set(self.missing)
        self.cond=next((self.cfg[i-1] for i in self.queue if i not in seen),None)
        if not self.cond:
            for executor in self.pools.values():executor.shutdown(wait=False)
            m.atomic(OUT/'summary.json',m.encode(self.history))
    def start(self):
        if self.cond and not self.data and not self.error:self.data=self.submit(init,{a:(a,self.cond) for a in ROOTS})
    def step(self,num,idx,images):
        if self.error:return dict(error=self.error)
        if not self.cond or self.cond['round']!=num or idx!=self.idx:return dict(resync=True)
        start=time.monotonic()
        try:data=self.submit(step,{a:(idx,images[a]) for a in ROOTS})
        except (ValueError,AssertionError) as err:
            print('Unverified',num,idx,str(err),flush=True)
            self.missing[num]=[idx,str(err)]
            m.atomic(OUT/'incomplete-resume.json',m.encode(self.missing))
            self.reset()
            return dict(resync=True)
        self.idx=min(idx+4,601)
        for a in ROOTS:self.series[a].extend(data[a]['rows'])
        self.data=data
        self.seconds+=time.monotonic()-start
        if self.idx<601:return self.view()
        summ=dict(num=num,seed=self.cond['seed'],events=self.events[num-1],
                  count={a:data[a]['count'] for a in ROOTS},matched={a:data[a]['matched'] for a in ROOTS})
        m.atomic(OUT/f'{num:03}.json.gz',gzip.compress(m.encode(dict(summary=summ,series=self.series)),compresslevel=2))
        self.history.append(summ)
        m.atomic(OUT/'summary.json',m.encode(self.history))
        print(len(self.history),num,summ['count'],summ['matched'],round(self.seconds,2),flush=True)
        self.reset()
        self.start()
        return dict(self.view(),last=summ,tail=data)

class API(c.API):
    def do_GET(self):
        if self.headers.get('Host')!=m.URL[7:]:return self.send_error(403)
        name=m.urlsplit(self.path).path[1:] or 'arc.html'
        if name in ('arc.html','arc.js','arc_view.js'):
            return self.reply((HERE/name).read_bytes(),'text/javascript' if name.endswith('js') else 'text/html; charset=utf-8')
        if name.startswith('review/') and name[7:].isdigit() and 1<=int(name[7:])<=100:
            f=OUT/f'{int(name[7:]):03}.json.gz'
            if f.exists():return self.reply(gzip.decompress(f.read_bytes()))
        if name in ('state','camera.js','soil') or name in m.b.ASSETS:return super().do_GET()
        return self.send_error(404)
    def do_POST(self):
        if self.headers.get('Host')!=m.URL[7:] or self.headers.get('Origin')!=m.URL or self.path!='/step' or self.headers.get('Content-Type')!='application/octet-stream':return self.send_error(403)
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 20<n<2000000:raise ValueError('size')
            raw=self.rfile.read(n)
            num,idx,*lengths=struct.unpack('<5I',raw[:20])
            if sum(lengths)+20!=n:raise ValueError('length')
            images={};off=20
            for a,l in zip(ROOTS,lengths):
                images[a]=raw[off:off+l];off+=l
                if not images[a].startswith(b'\xff\xd8'):raise ValueError('jpeg')
            with m.lock:
                result=m.run.step(num,idx,images)
            return self.reply(result)
        except Exception as e:
            traceback.print_exc()
            m.run.error=str(e)[:200] or 'Replay failed'
            return self.reply(dict(error=m.run.error),status=400)

if __name__=='__main__':
    server=m.ThreadingHTTPServer(('127.0.0.1',m.PORT),API)
    m.run=Run()
    print(m.URL,len(m.run.history),flush=True)
    if '--open' in sys.argv:webbrowser.open(m.URL)
    try:server.serve_forever()
    finally:
        for p in m.run.pools.values():p.shutdown()
        server.server_close()


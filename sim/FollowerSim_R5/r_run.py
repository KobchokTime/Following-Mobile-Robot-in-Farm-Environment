"""Fresh simulation R vs verified H+P and Q. One real inference worker per scene."""
import gzip,json,sys,webbrowser,time,io,csv,hashlib
from unittest.mock import patch
import trail_run as r,planner_r,q_trace
import q_run as baseline
from trail_run import c,m,HERE
from trail_audit import clearance
OUT=HERE/'identityHQR100'
ARC=HERE/'arc_diagnostics'
ROOTS={'A':r.prev.prev.OUT,'Q':baseline.OUT}
m.BASE=OUT
m.PORT=8932
m.URL='http://127.0.0.1:8932'
scenes=c.SCENES
def protocol():
    cfg=baseline.protocol()
    assert cfg==c.h.read(baseline.OUT/'manifest.json')
    old=c.h.read(baseline.OUT/'audit.json')
    assert old['verified']==100
    for i in range(1,101):
        assert m.digest(baseline.OUT/f'{i:03}.json.gz')==old['hashes'][str(i)]
    return dict(cfg,variant='R on Q / early bypass, predictive interception, continuous speed',
                order=['H+P','Q','R'],r_files={n:m.digest(HERE/n) for n in
                 ('planner_r.py','r_run.py','planner_q.py','q_run.py','q_trace.py','planner_p.py','planner_h.py','crowd_camera.js')},
                q_audit=m.digest(baseline.OUT/'audit.json'))

def init(scene,cond):
    global diag
    with patch.object(r.planner,'LocalPlan',planner_r.LocalPlan):
        start=r.init(scene,cond)
    diag=q_trace.trace(c.tracker.planner)
    return start

def frame(f,j,track,hud,info):
    return dict(info,t=f[0],gap=f[13],state=f[24],id=f[39],tracking=track[j//2][1],
       pose=[f[1],f[2],f[8]],target=f[9:11],guest=f[36],tree=f[37],
       clear=round(clearance(f),6) if f[37] else None,speed=f[14],cmd=f[16:18],
       hud={k:v for k,v in hud[j//4].items() if k!='cells'})

def step(idx,jpg):
    z=r.step(idx,jpg)
    pl=c.tracker.planner
    for j in range(idx,c.t.i,2):
        if j//2 in diag:diag[j//2]['p']=pl.telemetry[j//2]
    z['rows']=[frame(c.t.frames[j],j,c.tracker.trace,pl.hud,dict(diag.get(j//2,{}),q=pl.extra.get(j//2))) for j in range(idx,c.t.i,2)]
    if 'stats' in z:
        assert len(diag)==len(pl.decisions)
        assert sum(len(q['opts']) for q in diag.values())==pl.stats['predictions']
        z['stats']['p_diag']=diag
        z['stats']['q_info']=pl.extra
    return z

def light(z):
    return {k:z[k] for k in c.FIELDS+['reasons','hold_s','far_hold_s','stalled','peak_s','min_gap_m','past','plan_counts']}
def short(data):
    return dict(data,scores={s:light(z) for s,z in data['scores'].items()})
def raw(i):return json.loads(gzip.decompress((OUT/f'{i:03}.json.gz').read_bytes()))
def sources(i):
    cached=json.loads(gzip.decompress((ARC/f'{i:03}.json.gz').read_bytes()))
    result={}
    for a,root in ROOTS.items():
        if a=='Q':
            result[a]=baseline.replay(i)
            continue
        rec=r.raw(root,i)
        series={}
        assert rec['summary']['condition']==c.plan()[i-1]
        for s,fs in rec['frames'].items():
            z=rec['summary']['scores'][s]
            if s=='tree':
                series[s]=cached['series']['P' if a=='A' else a]
                for row in series[s]:row['hud'].pop('cells',None)
            else:
                assert z['plan_counts'].get('predictions',0)==0
                series[s]=[frame(fs[j],j,z['l_trace'],z['l_hud'],{}) for j in range(0,601,2)]
        result[a]=dict(series=series,scores=r.prev.prev.summary(rec))
    return result
def replay(i):
    rec=raw(i)
    series={}
    for s,fs in rec['frames'].items():
        z=rec['summary']['scores'][s]
        series[s]=[frame(fs[j],j,z['l_trace'],z['l_hud'],dict(z['p_diag'].get(str(j//2),{}),q=z['q_info'].get(str(j//2)))) for j in range(0,601,2)]
    return dict(series=series,scores=short(rec['summary'])['scores'])

def save(rows):
    m.atomic(OUT/'summary.json',m.encode(rows))
    fields=c.FIELDS+['hold_s','far_hold_s','past','stalled','peak_s','min_gap_m','reasons']
    buf=io.StringIO()
    w=csv.writer(buf)
    w.writerow([*c.plan()[0],'scene',*[a+'_'+k for a in ('HP','Q','R') for k in fields]])
    for row in rows:
        for s in scenes:
            w.writerow([*row['condition'].values(),s,*[z[k] if k!='reasons' else '+'.join(z[k]) for z in
                      [row['base'][a][s] for a in 'AQ']+[row['scores'][s]] for k in fields]])
    m.atomic(OUT/'results.csv',buf.getvalue().encode('utf-8-sig'))

class Run(m.Run):
    def __init__(self,cfg):
        self.cfg=cfg
        self.history=[]
        OUT.mkdir(exist_ok=True)
        path=OUT/'manifest.json'
        if path.exists():assert c.h.read(path)==cfg
        else:m.atomic(path,m.encode(cfg))
        for i in range(1,101):
            if not (OUT/f'{i:03}.json.gz').exists():break
            item=short(raw(i)['summary'])
            assert item['condition']==cfg['plan'][i-1]
            self.history.append(item)
        save(self.history)
        self.pools={s:m.ProcessPoolExecutor(max_workers=1) for s in scenes}
        self.error=''
        self.paused=False
        self.reset()
    def start(self):
        if not self.cond:
            for p in self.pools.values():p.shutdown(wait=False)
        if self.cond and not self.data and not self.error:
            i=self.cond['round']
            self.base={}
            for a,root in ROOTS.items():
                rec=r.raw(root,i)
                self.base[a]=r.prev.prev.summary(rec)
                if a=='Q':self.expected=rec['detections']
            super().start()
    def step(self,num,idx,images):
        if self.error:return dict(error=self.error)
        if not self.cond or idx!=self.idx or num!=self.cond['round']:return dict(resync=True)
        for s in scenes:
            if idx and s=='tree':continue
            if hashlib.sha256(images[s]).hexdigest()!=self.expected[s][idx//4][0]:
                print('camera mismatch',num,idx,s,flush=True)
                self.reset()
                return dict(error=f'Camera mismatch #{num}/{idx}/{s}')
        start=time.monotonic()
        data=self.submit(step,{s:(idx,images[s]) for s in scenes})
        for s in scenes:self.series[s].extend(data[s]['rows'])
        self.idx=min(idx+4,601)
        self.data=data
        self.seconds+=time.monotonic()-start
        if self.idx<601:return self.view()
        scores={s:d.pop('stats') for s,d in data.items()}
        frames={s:d.pop('frames') for s,d in data.items()}
        detections={s:d.pop('detections') for s,d in data.items()}
        paired={s:dict(first=ds[0][0]==self.expected[s][0][0],
            same_jpg=sum(u[0]==v[0] for u,v in zip(ds,self.expected[s])),
            same_boxes=sum(u[1]==v[1] for u,v in zip(ds,self.expected[s]))) for s,ds in detections.items()}
        summary=dict(condition=self.cond,base=self.base,scores=scores,paired=paired,
                     passed=sum(z['passed'] for z in scores.values()),server_seconds=round(self.seconds,3))
        m.atomic(OUT/f'{num:03}.json.gz',gzip.compress(m.encode(dict(summary=summary,frames=frames,detections=detections)),compresslevel=2))
        row=short(summary)
        self.history.append(row)
        save(self.history)
        tree=scores['tree']
        print(num,summary['passed'],[s for s in scenes if not paired[s]['first']],tree['stalled'],tree['plan_counts'].get('reverse_ticks',0),round(self.seconds,1),flush=True)
        self.reset()
        self.start()
        return dict(self.view(),last=row,tail=data)
class API(c.API):
    def do_GET(self):
        if self.headers.get('Host')!=m.URL[7:]:return self.send_error(403)
        name=m.urlsplit(self.path).path[1:] or 'r.html'
        if name in ('r.html','r_view.js','r_live.js'):
            return self.reply((HERE/name).read_bytes(),'text/javascript' if name.endswith('js') else 'text/html; charset=utf-8')
        key,_,arg=name.partition('/')
        if key in ('base','review') and arg.isdigit() and 1<=int(arg)<=(100 if key=='base' else len(m.run.history)):
            return self.reply((sources if key=='base' else replay)(int(arg)))
        if name in ('state','camera.js','soil','results.csv','manifest.json','summary.json') or name in m.b.ASSETS:return super().do_GET()
        return self.send_error(404)
if __name__=='__main__':
    class Local(m.ThreadingHTTPServer):
        allow_reuse_address=False
    server=Local(('127.0.0.1',m.PORT),API)
    cfg=protocol()
    m.ORDER=scenes
    m.initialize=init
    m.run=Run(cfg)
    print(m.URL,len(m.run.history),flush=True)
    if '--open' in sys.argv:webbrowser.open(m.URL)
    try:server.serve_forever()
    finally:
        for p in m.run.pools.values():p.shutdown()
        server.server_close()

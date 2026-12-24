"""Sim-only S ablation. Three omissions, each with three isolated inference and physics processes."""
import sys,json,io,csv,time,gzip,hashlib,struct,traceback,webbrowser
from unittest.mock import patch
import s_run as full
from s_run import c,r,m,HERE,scenes,light,frame
from s_variants import StudyPlan,ARMS,FEATURES
from l_variants import BaselineScore
OUT=HERE/'S_ablation100'
ROOTS={'B':full.baseline.OUT,'S':full.OUT}
ALL=('B','S',*ARMS)
KEYS=[a+s for a in ARMS for s in scenes]
INPUTS=['cross','twin',*[a+'tree' for a in ARMS]]
m.BASE=OUT
m.PORT=8936
m.URL='http://127.0.0.1:8936'
def protocol():
    cfg=full.protocol()
    assert cfg==c.h.read(full.OUT/'manifest.json')
    cert=c.h.read(full.OUT/'audit.json')
    assert cert['verified']==len(set(x['seed'] for x in cfg['plan']))==100
    for i in range(1,101):
        assert cert['hashes'][str(i)]==m.digest(full.OUT/f'{i:03}.json.gz')
    return dict(cfg,variant='S leave one out',omitted=FEATURES,order=list(ALL),
        sources=['archived R-I','archived S','fresh S-C','fresh S-O','fresh S-G'],
        s_ablation_files={k:m.digest(HERE/k) for k in ['s_study.py','s_variants.py']},
        s_audit=m.digest(full.OUT/'audit.json'))

def initialize(key,cond):
    arm,s=key[0],key[1:]
    with patch.object(full.planner_s,'LocalPlan',lambda t,steer:StudyPlan(t,steer,arm)):
        z=full.init(s,cond)
    assert c.tracker.planner.drop==arm and c.tracker.planner.omit=='I'
    assert type(c.tracker.mem) is (BaselineScore if arm=='O' else full.planner_s.HiddenTrack)
    return z

def advance(key,idx,image):
    assert key[0]==c.tracker.planner.drop and key[1:]==c.scene
    result=full.step(idx,image)
    if 'stats' in result:
        z=result['stats']
        z['omitted']=FEATURES[key[0]]
        assert not z['plan_counts'].get(z['omitted']+'_ticks',0)
        assert not z['plan_counts'].get('lead_ticks',0)
    return result

def raw(i):
    return json.loads(gzip.decompress((OUT/f'{i:03}.json.gz').read_bytes()))
def sources(i):
    return dict(B=full.compact(full.reference('I',i)),S=full.replay(i))
def replay(i):
    result={}
    for a,rec in raw(i)['records'].items():
        series={}
        for s,fs in rec['frames'].items():
            z=rec['summary']['scores'][s]
            series[s]=[frame(fs[j],j,z['l_trace'],z['l_hud'],dict(z['p_diag'].get(str(j//2),{}),q=z['q_info'].get(str(j//2)))) for j in range(0,601,2)]
        result[a]=dict(series=series,scores=full.short(rec['summary'])['scores'])
    return result
FIELDS=c.FIELDS+['hold_s','far_hold_s','past','stalled','peak_s','min_gap_m','reasons']
def prefix(a):return {'B':'RI','S':'S'}.get(a,'S_minus_'+a)
def reference(a,i):return full.reference('I',i) if a=='B' else full.raw(i)
def table(rows):
    buf=io.StringIO()
    w=csv.writer(buf)
    w.writerow([*c.plan()[0],'scene',*[prefix(a)+'_'+k for a in ALL for k in FIELDS]])
    for row in rows:
        for s in scenes:
            w.writerow([*row['condition'].values(),s,*[z[k] if k!='reasons' else '+'.join(z[k])
                for z in [row['models'][a][s] for a in ALL] for k in FIELDS]])
    return buf.getvalue().encode('utf-8-sig')
def save(rows):
    m.atomic(OUT/'summary.json',m.encode(rows))
    m.atomic(OUT/'results.csv',table(rows))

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
            item=raw(i)['metrics']
            assert item['condition']==cfg['plan'][i-1]
            self.history.append(item)
        save(self.history)
        self.pools={k:m.ProcessPoolExecutor(max_workers=1) for k in KEYS}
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
                rec=reference(a,i)
                assert rec['summary']['condition']==self.cond
                self.base[a]={s:light(z) for s,z in rec['summary']['scores'].items()}
                if a=='B':self.expected=rec['detections']
            super().start()
    def step(self,num,idx,images):
        if self.error:return dict(error=self.error)
        if not self.cond or idx!=self.idx or num!=self.cond['round']:return dict(resync=True)
        args={}
        for k in KEYS:
            s=k[1:]
            image=images[k if s=='tree' else s]
            if s!='tree':
                # Only share a rendered control frame when every camera input matches.
                for v in ('pose','travel','guest','tree'):
                    assert self.data[k][v]==self.data[ARMS[0]+s][v],(num,idx,k,v)
            if (not idx or s!='tree') and hashlib.sha256(image).hexdigest()!=self.expected[s][idx//4][0]:
                print('camera mismatch',num,idx,k,flush=True)
                self.reset()
                return dict(error=f'Camera mismatch #{num}/{idx}/{k}')
            args[k]=(k,idx,image)
        start=time.monotonic()
        data=self.submit(advance,args)
        for k in KEYS:self.series[k].extend(data[k]['rows'])
        self.idx=min(idx+4,601)
        self.data=data
        self.seconds+=time.monotonic()-start
        if self.idx<601:return self.view()
        models=dict(self.base)
        records={}
        for a in ARMS:
            scores={s:data[a+s].pop('stats') for s in scenes}
            frames={s:data[a+s].pop('frames') for s in scenes}
            detections={s:data[a+s].pop('detections') for s in scenes}
            summary=dict(condition=self.cond,scores=scores,passed=sum(x['passed'] for x in scores.values()))
            models[a]={s:light(z) for s,z in scores.items()}
            records[a]=dict(summary=summary,frames=frames,detections=detections)
        row=dict(condition=self.cond,models=models)
        m.atomic(OUT/f'{num:03}.json.gz',gzip.compress(m.encode(dict(metrics=row,records=records)),compresslevel=2))
        self.history.append(row)
        save(self.history)
        print(num,*[sum(z['passed'] for z in models[a].values()) for a in ALL],round(self.seconds,1),flush=True)
        self.reset()
        self.start()
        return dict(self.view(),last=row,tail=data)

class API(c.API):
    def do_GET(self):
        if self.headers.get('Host')!=m.URL[7:]:return self.send_error(403)
        name=m.urlsplit(self.path).path[1:] or 's_study.html'
        if name in ('s_study.html','ss_view.js','ss_live.js'):
            return self.reply((HERE/name).read_bytes(),'text/javascript' if name.endswith('js') else 'text/html; charset=utf-8')
        key,_,arg=name.partition('/')
        if key in ('base','review') and arg.isdigit() and 1<=int(arg)<=(100 if key=='base' else len(m.run.history)):
            return self.reply((sources if key=='base' else replay)(int(arg)))
        if name in ('state','camera.js','soil','results.csv','manifest.json','summary.json') or name in m.b.ASSETS:return super().do_GET()
        return self.send_error(404)
    def do_POST(self):
        if self.path!='/step':return self.send_error(404)
        if self.headers.get('Host')!=m.URL[7:] or self.headers.get('Origin')!=m.URL or self.headers.get('Content-Type')!='application/octet-stream':return self.send_error(403)
        n=int(self.headers.get('Content-Length','0'))
        if not 28<n<5000000:return self.send_error(400)
        packet=self.rfile.read(n)
        num,idx,*sizes=struct.unpack_from('<7I',packet)
        if sum(sizes)+28!=n:return self.send_error(400)
        images={};offset=28
        for k,size in zip(INPUTS,sizes):
            images[k]=packet[offset:offset+size];offset+=size
            if size<1000 or not images[k].startswith(b'\xff\xd8'):return self.send_error(400)
        with m.lock:
            try:result=m.run.step(num,idx,images)
            except Exception as exc:
                traceback.print_exc()
                m.run.error=str(exc)[:200] or type(exc).__name__
                return self.reply(dict(error=m.run.error))
        self.reply(result)

if __name__=='__main__':
    class Local(m.ThreadingHTTPServer):
        allow_reuse_address=False
    server=Local(('127.0.0.1',m.PORT),API)
    cfg=protocol()
    m.ORDER=KEYS
    m.initialize=initialize
    m.run=Run(cfg)
    print(m.URL,len(m.run.history),flush=True)
    if '--open' in sys.argv:webbrowser.open(m.URL)
    try:server.serve_forever()
    finally:
        for p in m.run.pools.values():p.shutdown()
        server.server_close()

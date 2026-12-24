"""New paired 1000-round holdout. Both arms run from scratch on the same camera clock."""
import sys,time,math,json,gzip,hashlib,csv,io,struct,webbrowser,traceback
import monte as m
import adaptive,recovery,rough_fusion,steering
from ablation import score
HERE=m.b.HERE
OUT=HERE/'holdout1000'
m.BASE=OUT
m.PORT=8906
m.URL='http://127.0.0.1:8906'
N=1000
MASTER=959848932956649
ARMS='AB'
def read(path):return json.loads(path.read_bytes())
def manifest():
    prior=HERE/'ablation100'/'manifest.json'
    assert m.digest(prior)=='fd309ea14633240461aff9f6188df38dde7fd20cb592f468748c8a1b66d20bcd'
    base=read(prior)
    for name,digest in base['files'].items():assert m.digest(HERE/name)==digest,name
    old=base['base']
    assert m.manifest()=={k:v for k,v in old.items() if k not in ('variant','tracking','steering','recovery')}
    for layer in ('variant','tracking','steering','recovery'):
        for name,digest in old[layer]['files'].items():assert m.digest(HERE/name)==digest,name
    excluded=set()
    for d in ('adaptive100','mc100','recovery100','rough100','scan100','steer100','tracking100','ablation100','ablation-port-check'):
        previous=read(HERE/d/'manifest.json')
        previous=previous.get('base',previous)
        excluded.update(x['seed'] for x in previous['plan'])
        excluded.add(previous['seed'])
    assert MASTER not in excluded
    old_n,old_seed=m.N,m.SEED
    try:
        m.N,m.SEED=N,MASTER
        plan=m.plan()
    finally:
        m.N,m.SEED=old_n,old_seed
    assert len(set(x['seed'] for x in plan)-excluded)==N
    cfg=dict(master=MASTER,excluded=sorted(excluded),plan=plan,base_hash=m.digest(prior),
                arms={k:base['arms'][k] for k in ARMS},source=m.manifest()['source'],
                params=old['params'],goals=m.GOAL,sync=m.SYNC,scenes=m.ORDER,conf=.25,columns=m.b.COLUMNS,
                files={f:m.digest(HERE/f) for f in ('holdout.py','holdout.js','holdout.html','mc.css')})
    original=OUT/'initial'/'manifest.json'
    if original.exists():
        assert m.digest(original)=='b115834876107651dde753e82dce13d103b14cd820c8d3f39f7d9df3b02abb9b'
        initial=read(original)
        original_files=dict(cfg['files'],**{'holdout.py':m.digest(original.parent/'holdout.py')})
        assert initial==dict(cfg,files=original_files),'protocol must remain identical'
        cfg['continuation']=dict(initial_manifest=m.digest(original),completed=615,
            reason='At 616 the first attempt stopped before save on missing fusion. Re-run same seed. Record no acquisition as failure, retaining all trial criteria.')
    return cfg

def validate_calls(st):
    calls=st['steering'].get('calls',0)
    if st['fused']==0:
        assert st['adaptive_calls']==calls==0 and not st['passed'] and 'fusion' in st['reasons']
    else:
        assert st['adaptive_calls']>0 and calls>0

def init(scene,condition):
    global pair,travel,shared
    pair={}
    travel=0.
    shared=0
    for k in ARMS:
        init_state=m.initialize(scene,condition)
        t=m.b.trial
        obs=adaptive.install(t.bus)
        tracker=(rough_fusion if k=='A' else recovery).attach(t)
        controller=steering.Steering(t.bus)
        pair[k]=(t,obs,tracker,controller,[])
    return dict(A=init_state['pose'],B=init_state['pose'],travel=0.)

def step(idx,buf):
    global travel,shared
    images=struct.unpack_from('<I',buf)[0]
    jpg=buf[4:4+images]
    other=buf[4+images:]
    ta,tb=pair['A'][0],pair['B'][0]
    assert ta.i==tb.i==idx
    if ta.pose()==tb.pose():
        assert not other
        shared+=1
    else:assert other
    out={}
    for k in ARMS:
        t,obs,tracker,controller,ev=pair[k]
        if k=='A' or other:
            img=jpg if k=='A' else other
            boxes,centers=m.detector.detect(img,idx*.05)
            assert m.detector.model.model.predictor.args.conf==.25
            observation=[hashlib.sha256(img).hexdigest(),boxes,centers]
        ev.append(observation)
        t.advance(observation[1:])
        fs=t.frames[idx:]
        out[k]=[float(x) for x in t.pose()] if t.i<601 else None
        if k=='A':
            travel+=sum(x[12] for x in fs)*.05
            out['old']=[[x[13],int(x[24]=='LOST'),round(abs(x[15])*180/math.pi,2),x[14],x[24]] for x in fs]
        else:
            out.update(rows=[[x[j] for j in (0,13,14,22,24,32,33)]+[round(abs(x[15])*180/math.pi,2)] for x in fs],
                       boxes=fs[0][34],travel=travel)
        if t.i==601:
            assert len(ev)==151 and t.nobs==151
            st=score(t,obs,tracker,controller)
            validate_calls(st)
            assert 'trim' not in st['steering']
            st['shared']=shared
            out['stats'+k]=st
            out['archive'+k]=dict(frames=t.frames,detections=ev)
    return out

def filename(i):return OUT/f'{i:04d}.json.gz'
def summary_path(i):return OUT/f'{i:04d}.json'
def paired(rows):
    f=io.StringIO()
    w=csv.writer(f)
    fields='passed coverage rmse lost_s peak_deg off_axis_s hits contact fused'.split()
    w.writerow(['round','seed','pace','rough','light','delay','noise','scene',*[k+'_'+x for k in ARMS for x in fields],'B_hold','B_confirmed','shared'])
    for r in rows:
        for s in m.ORDER:
            z=r['B']['scores'][s]
            w.writerow([*[r['condition'][k] for k in ('round','seed','pace','rough','light','delay','noise')],s,
                       *[r[k]['scores'][s][x] for k in ARMS for x in fields],z['tracking'].get('hold',0),z['tracking'].get('confirmed_after_timeout',0),z['shared']])
    return f.getvalue().encode('utf-8-sig')

def save(history):
    m.atomic(OUT/'summary.json',m.encode(history))
    m.atomic(OUT/'paired.csv',paired(history))
def unpack(i):
    blob=filename(i).read_bytes()
    r=json.loads(gzip.decompress(blob))
    entry=r['summary']
    entry['sha256']=hashlib.sha256(blob).hexdigest()
    return entry,r['data']

class Run(m.Run):
    def __init__(self):
        OUT.mkdir(exist_ok=True)
        self.cfg=manifest()
        mp=OUT/'manifest.json'
        if mp.exists():
            assert self.cfg==read(mp),'holdout mismatch'
        else:m.atomic(mp,m.encode(self.cfg))
        self.history=[]
        for i,c in enumerate(self.cfg['plan'],1):
            if not filename(i).exists():break
            if not summary_path(i).exists():m.atomic(summary_path(i),m.encode(unpack(i)[0]))
            row=read(summary_path(i))
            assert row['condition']==c and row['sha256']==m.digest(filename(i))
            self.history.append(row)
        save(self.history)
        self.pools={s:m.ProcessPoolExecutor(max_workers=1) for s in m.ORDER}
        self.paused=False
        self.error=''
        self.reset()
    def reset(self):
        self.data={};self.idx=0;self.seconds=0.;self.series={s:[] for s in m.ORDER};self.old={s:[] for s in m.ORDER}
        self.cond=self.cfg['plan'][len(self.history)] if len(self.history)<N else None
    def start(self):
        if self.cond and not self.data and not self.error:
            self.data=self.submit(init,{s:(s,self.cond) for s in m.ORDER})
    def view(self,all_rows=False):
        d=super().view(all_rows)
        d['total']=N
        if all_rows:d['old']=self.old
        return d
    def step(self,no,idx,images):
        if not self.cond or self.paused or self.error or self.cond['round']!=no or idx!=self.idx:
            return dict(resync=True)
        clock=time.monotonic()
        data=self.submit(step,{s:(idx,images[s]) for s in m.ORDER})
        self.idx=min(idx+4,601)
        self.data=data
        for s in m.ORDER:
            self.series[s].extend(data[s]['rows'])
            self.old[s].extend(data[s]['old'])
        self.seconds+=time.monotonic()-clock
        if self.idx!=601:return self.view()
        row=dict(condition=self.cond,seconds=round(self.seconds,3))
        payload={}
        for k in ARMS:
            scores={s:data[s].pop('stats'+k) for s in m.ORDER}
            row[k]=dict(condition=self.cond,scores=scores,passed=sum(z['passed'] for z in scores.values()))
            payload[k]={s:data[s].pop('archive'+k) for s in m.ORDER}
        blob=gzip.compress(m.encode(dict(summary=row,data=payload)),compresslevel=2)
        m.atomic(filename(no),blob)
        row['sha256']=hashlib.sha256(blob).hexdigest()
        m.atomic(summary_path(no),m.encode(row))
        self.history.append(row)
        save(self.history)
        print(no,row['A']['passed'],row['B']['passed'],self.seconds,flush=True)
        self.reset()
        self.start()
        return dict(self.view(),last=row,tail=data)

class API(m.API):
    def do_GET(self):
        if self.headers.get('Host')!=m.URL[7:]:return self.send_error(403)
        name=m.urlsplit(self.path).path[1:] or 'holdout.html'
        if name in ('holdout.html','holdout.js'):
            return self.reply((HERE/name).read_bytes(),'text/javascript' if name.endswith('js') else 'text/html; charset=utf-8')
        if name=='paired.csv':return self.reply((OUT/name).read_bytes(),'text/csv')
        if name=='final' and len(m.run.history)==N:
            _,z=unpack(N)
            return self.reply(dict(series={s:[[x[j] for j in (0,13,14,22,24,32,33)]+[round(abs(x[15])*180/math.pi,2)] for x in z['B'][s]['frames']] for s in m.ORDER},
                  old={s:[[x[13],int(x[24]=='LOST'),round(abs(x[15])*180/math.pi,2),x[14],x[24]] for x in z['A'][s]['frames']] for s in m.ORDER}))
        if name in ('mc.js','mc.html'):return self.send_error(404)
        super().do_GET()
    def do_POST(self):
        if self.path!='/step':return super().do_POST()
        if self.headers.get('Host')!=m.URL[7:] or self.headers.get('Origin')!=m.URL or self.headers.get('Content-Type')!='application/octet-stream':
            return self.send_error(403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 28<size<6600000:return self.send_error(400)
            raw=self.rfile.read(size)
            no,idx,*lens=struct.unpack_from('<7I',raw)
            if sum(lens)+28!=size:return self.send_error(400)
            images={}
            off=28
            for s,n in zip(m.ORDER,lens):
                chunk=raw[off:off+n];off+=n
                split=struct.unpack_from('<I',chunk)[0]+4
                if not 1004<=split<=n or not chunk[4:].startswith(b'\xff\xd8') or (n>split and not chunk[split:].startswith(b'\xff\xd8')):return self.send_error(400)
                images[s]=chunk
            with m.lock:
                try:result=m.run.step(no,idx,images)
                except Exception as e:
                    m.run.error=str(e)[:150] or type(e).__name__
                    raise
            self.reply(result)
        except Exception as e:
            traceback.print_exc()
            self.reply(dict(error=str(e)[:150] or type(e).__name__),status=400)

if __name__=='__main__':
    try:server=m.ThreadingHTTPServer(('127.0.0.1',m.PORT),API)
    except OSError:
        if '--open' not in sys.argv:raise
        from urllib.request import urlopen
        assert json.load(urlopen(m.URL+'/manifest.json',timeout=5))==manifest()
        webbrowser.open(m.URL)
    else:
        m.run=Run()
        print(m.URL,'completed:',len(m.run.history),flush=True)
        if '--open' in sys.argv:webbrowser.open(m.URL)
        try:server.serve_forever()
        finally:
            for p in m.run.pools.values():p.shutdown()
            server.server_close()

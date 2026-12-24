"""R5 matched-condition Monte Carlo runner. Local CPU inference, WebGL camera."""
import os, sys, time, math, random, gzip, csv, io, json, hashlib, traceback
from threading import Lock
from concurrent.futures import ProcessPoolExecutor
from urllib.parse import urlsplit
from http.server import ThreadingHTTPServer
import bench as b
from physics import np
from pipeline import Detector

BASE=b.HERE/'mc100'
PORT=8898
URL=f'http://127.0.0.1:{PORT}'
N=100
SEED=20261217
GOAL=dict(gap=1.2,tol=.3,band=85,rmse=.26)
ORDER=list(b.SCENES)
CONTROL=dict(gain=1.15,turn=1.2,brake=1.,ff=1.4)
SYNC=dict(lidar_edge_deg=35,lidar_track_after_s=.2)
CONF=.45
def plan():
    rng=random.Random(SEED)
    return [dict(round=i+1,pace=round(rng.uniform(.4,.7),4),rough=rng.randint(12,40),
                 light=round(rng.uniform(.65,1.35),4),delay=rng.choice([.1,.15,.2,.25,.3]),
                 noise=round(rng.uniform(.005,.025),6),seed=rng.randrange(1,2**32)) for i in range(N)]

def atomic(path,blob):
    tmp=path.with_suffix(path.suffix+'.part')
    tmp.write_bytes(blob)
    os.replace(tmp,path)

def encode(o):return json.dumps(o,separators=(',',':'),allow_nan=False).encode()
def initialize(scene,cond):
    global travel, detector, evidence
    if 'detector' not in globals():
        import openvino as ov
        original=ov.Core.compile_model
        def limited(self,*args,**kw):
            kw['config']=dict(kw.get('config') or {},INFERENCE_NUM_THREADS=4,ENABLE_CPU_PINNING=False)
            return original(self,*args,**kw)
        ov.Core.compile_model=limited
        detector=Detector()
        detector.model.model.overrides['conf']=CONF
    travel=0.
    evidence=[]
    p=dict(b.DEFAULT,**CONTROL)
    for name in ('pace','rough','noise'):p[name]=cond[name]
    pose=b.worker_start(scene,p,True,SYNC)
    # Keep the controller's configured latency at 200 ms while changing only image delivery.
    b.trial.p=dict(b.trial.p,delay=cond['delay'])
    b.trial.rng=np.random.default_rng(cond['seed'])
    return dict(pose=pose,travel=travel)

def advance(idx,jpg):
    global travel
    trial=b.trial
    assert trial.i==idx and trial.full
    boxes,centroids=detector.detect(jpg,idx*.05)
    if detector.model.model.predictor.args.conf!=.25:
        raise RuntimeError('Effective YOLO threshold changed')
    evidence.append([hashlib.sha256(jpg).hexdigest(),boxes,centroids])
    trial.advance((boxes,centroids))
    rows=trial.frames[idx:]
    travel+=sum(x[12] for x in rows)*.05
    f=rows[-1]
    out=dict(rows=[[x[k] for k in (0,13,14,22,24,32,33)] for x in rows],
             boxes=rows[0][34],travel=travel,pose=[float(x) for x in trial.pose()] if trial.i<601 else None)
    if trial.i==601:
        assert len(evidence)==151
        stats=trial.result()['score']
        stats.pop('band')
        out.update(stats={**stats,**b.evaluate(trial.frames,trial.p,GOAL)},frames=trial.frames,detections=evidence)
    return out

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def manifest():
    source=(b.R4/'provenance.txt').read_text().splitlines()
    for line in source[1:]:
        sha,name=line.split()
        if digest(b.R4/name)!=sha:raise ValueError('R4 source mismatch: '+name)
    ref=json.loads((b.HERE/'profiles.json').read_bytes())[0]
    assert ref==dict(control=CONTROL,edge=35,after=.2,conf=CONF)
    return dict(version=1,model='R4 YOLOv8n OpenVINO CPU',source=source,seed=SEED,plan=plan(),
                scenes=ORDER,goals=GOAL,params=dict(b.DEFAULT,**CONTROL),sync=SYNC,conf=CONF,
                conf_effective=.25,conf_note='conf is the requested override. Ultralytics predict sets effective threshold 0.25.',
                columns=b.COLUMNS,observation=['jpeg_sha256','boxes','centroids'],
                environment='pace m/s, rough mm, light multiplier, delivery delay s, lidar noise m, scan seed',
                files={f:digest(b.R4/f) for f in ['engine.py','pipeline.py','physics.py','web/world.js','web/walker.glb']})

def save_summary(summary):
    buf=io.StringIO()
    writer=csv.writer(buf)
    fields='passed coverage rmse minimum contact hits images lost fused travel roll'.split()
    writer.writerow(['round','scene','pace_mps','rough_mm','light','delay_s','noise_m','seed',*fields,'reasons'])
    for item in summary:
        c=item['condition']
        for s in ORDER:
            z=item['scores'][s]
            writer.writerow([c['round'],s,*[c[n] for n in ('pace','rough','light','delay','noise','seed')],
                             *[z[n] for n in fields],'+'.join(z['reasons'])])
    atomic(BASE/'results.csv',buf.getvalue().encode('utf-8-sig'))
    atomic(BASE/'summary.json',encode(summary))

class Run:
    def __init__(self):
        BASE.mkdir(exist_ok=True)
        self.cfg=manifest()
        mp=BASE/'manifest.json'
        if mp.exists():
            old=json.loads(mp.read_bytes())
            if old=={k:v for k,v in self.cfg.items() if k not in ('conf_note','conf_effective')}:
                atomic(mp,encode(self.cfg))
            elif old!=self.cfg:raise ValueError('Experiment config changed')
        else:atomic(mp,encode(self.cfg))
        self.history=[]
        for i in range(N):
            p=BASE/f'{i+1:03}.json.gz'
            if not p.exists():break
            with gzip.open(p) as f:rec=json.load(f)
            assert rec['summary']['condition']==self.cfg['plan'][i]
            self.history.append(rec['summary'])
        save_summary(self.history)
        self.pools={s:ProcessPoolExecutor(max_workers=1) for s in ORDER}
        self.paused=False
        self.error=''
        self.reset()
    def reset(self):
        self.data={};self.idx=0;self.seconds=0.;self.series={s:[] for s in ORDER}
        self.cond=self.cfg['plan'][len(self.history)] if len(self.history)<N else None
    def submit(self,fn,args):
        jobs={s:self.pools[s].submit(fn,*args[s]) for s in ORDER}
        return {s:j.result() for s,j in jobs.items()}
    def start(self):
        if self.cond and not self.data and not self.error:
            self.data=self.submit(initialize,{s:(s,self.cond) for s in ORDER})
    def view(self,all_rows=False):
        d=dict(condition=self.cond,index=self.idx,paused=self.paused,done=len(self.history),
               error=self.error,scenes=ORDER,total=N,seconds=self.seconds,live=self.data)
        if all_rows:d.update(history=self.history,series=self.series,goals=GOAL)
        return d
    def step(self,round_no,idx,images):
        if not self.cond or self.paused or self.error or self.cond['round']!=round_no or idx!=self.idx:
            return dict(resync=True)
        t=time.monotonic()
        data=self.submit(advance,{s:(idx,images[s]) for s in ORDER})
        self.idx=min(idx+4,601)
        self.data=data
        for s in ORDER:self.series[s].extend(data[s]['rows'])
        self.seconds+=time.monotonic()-t
        if self.idx==601:
            scores={s:data[s].pop('stats') for s in ORDER}
            summary=dict(condition=self.cond,scores=scores,passed=sum(v['passed'] for v in scores.values()),
                        worst=max(v['rmse'] for v in scores.values()),server_seconds=round(self.seconds,3))
            payload=dict(summary=summary,frames={s:data[s].pop('frames') for s in ORDER},
                         detections={s:data[s].pop('detections') for s in ORDER})
            atomic(BASE/f'{round_no:03}.json.gz',gzip.compress(encode(payload),compresslevel=2))
            self.history.append(summary)
            save_summary(self.history)
            print(round_no,summary['passed'],round(summary['worst'],4),flush=True)
            self.reset()
            self.start()
            return dict(self.view(),last=summary,tail=data)
        return self.view()

lock=Lock()
class API(b.API):
    protocol_version='HTTP/1.1'
    def do_GET(self):
        if self.headers.get('Host')!=URL[7:]:return self.send_error(403)
        name=urlsplit(self.path).path[1:] or 'mc.html'
        if name=='state':
            with lock:
                run.start()
                return self.reply(run.view(True))
        if name in ('results.csv','summary.json','manifest.json'):
            return self.reply((BASE/name).read_bytes(),'text/csv' if name.endswith('csv') else 'application/json')
        if name in ('mc.html','mc.css','mc.js'):
            return self.reply((b.HERE/name).read_bytes(),{'html':'text/html; charset=utf-8','css':'text/css','js':'text/javascript'}[name.split('.')[1]])
        if name=='camera.js':
            return self.reply((b.R4/'web/world.js').read_bytes()+b"""
export function illumination(scale){
 sun.intensity=2.35*scale
 scene.children.forEach(o=>{if(o.isHemisphereLight)o.intensity=1.8*scale})
}""",'text/javascript')
        if name in b.ASSETS or name=='soil':return super().do_GET()
        return self.send_error(404)
    def do_POST(self):
        if (self.headers.get('Host')!=URL[7:] or self.headers.get('Origin')!=URL or
            self.headers.get('Content-Type')!='application/octet-stream' or self.path not in ('/step','/pause','/resume')):
            return self.send_error(403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<=n<=3300000:raise ValueError('Invalid payload')
            raw=self.rfile.read(n)
            if self.path=='/step':
                import struct
                num,idx,*lengths=struct.unpack('<7I',raw[:28])
                if sum(lengths)+28!=n or not all(1000<x<650000 for x in lengths):raise ValueError('Bad lengths')
                images={};offset=28
                for s,size in zip(ORDER,lengths):
                    images[s]=raw[offset:offset+size];offset+=size
                    if not images[s].startswith(b'\xff\xd8'):raise ValueError('JPEG required')
            with lock:
                if self.path=='/step':
                    try:result=run.step(num,idx,images)
                    except Exception as exc:
                        run.error=str(exc)[:200] or 'Worker failed'
                        raise
                else:
                    run.paused=self.path=='/pause'
                    result=run.view()
            return self.reply(result)
        except Exception as exc:
            traceback.print_exc()
            return self.reply(dict(error=str(exc)[:200] or 'Invalid input'),status=400)

if __name__=='__main__':
    import webbrowser
    try:server=ThreadingHTTPServer(('127.0.0.1',PORT),API)
    except OSError:
        if '--open' not in sys.argv:raise
        from urllib.request import urlopen
        assert json.load(urlopen(URL+'/manifest.json',timeout=5))==manifest()
        webbrowser.open(URL)
    else:
        run=Run()
        print(URL,'completed:',len(run.history),flush=True)
        if '--open' in sys.argv:webbrowser.open(URL)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:
            server.server_close()
            for p in run.pools.values():p.shutdown()

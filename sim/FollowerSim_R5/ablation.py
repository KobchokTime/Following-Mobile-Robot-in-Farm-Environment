"""R5 paired factorial experiment. Cache detector output only along a verified trajectory."""
import csv,gzip,json,math,hashlib,sys,time,threading,webbrowser,traceback
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from http.server import ThreadingHTTPServer
import monte as m
import steering,rough_fusion,recovery,adaptive

HERE=Path(__file__).resolve().parent
OUT=HERE/'ablation100'
REF={'A':HERE/'steer100','D':HERE/'recovery100'}
MATCH={'B':'A','C':'D'}
SCENES=m.ORDER
m.URL='http://127.0.0.1:8905'
m.PORT=8905
PIN={'A':'e040e5a9aba6aa11867946caee1c5da7fbff67ba83f0712b1376df30e6639e4a',
     'D':'e0cc3c18079420787e07a833766d2aaaa5ef60d5f5c291ac427d7d248dacb016'}
def read(p):return json.loads(p.read_bytes())
def gz(p):return json.loads(gzip.decompress(p.read_bytes()))
def file(i):return f'{i:03d}.json.gz'
def check(ok,what):
    if not ok:raise ValueError(what)
def setup():
    cfg=read(REF['D']/'manifest.json')
    check(m.manifest()=={k:v for k,v in cfg.items() if k not in ('variant','tracking','steering','recovery')},'experiment mismatch')
    for layer in ('variant','tracking','steering','recovery'):
        for name,sha in cfg[layer]['files'].items():
            check(m.digest(HERE/name)==sha,'changed '+name)
    check(m.URL=='http://127.0.0.1:8905','incorrect port')
    check(m.digest(REF['D']/'manifest.json')=='da8e38071c9f89a95120e70ab0c143b5e36e262486948462e2fe694f393eccdb','manifest integrity')
    for k,d in REF.items():
        check(m.digest(d/'audit.json')==PIN[k],'audit '+k)
        check(read(d/'manifest.json')['plan']==m.plan(),'plan '+k)
    return dict(base=cfg,arms={'A':'Steering','B':'Steering + reacquisition','C':'Steering + turn speed','D':'Steering + both'},
                references=PIN,cache=MATCH,files={f:m.digest(HERE/f) for f in ['ablation.py','ablation.html','monte.py','bench.py','recovery.py','steering.py','rough_fusion.py','adaptive.py']})

def archive(k,i):
    d=REF[k]
    raw=(d/file(i)).read_bytes()
    check(hashlib.sha256(raw).hexdigest()==read(d/'audit.json')['archives'][file(i)],'reference changed')
    doc=json.loads(gzip.decompress(raw))
    check(doc['summary']['condition']==m.plan()[i-1],'condition')
    return doc

def score(t,obs,track,steer):
    fs=t.frames
    z=t.result()['score']
    z.pop('band')
    return dict(z,**m.b.evaluate(fs,t.p,m.GOAL),adaptive_calls=obs.calls,tracking=dict(track.stats),steering=dict(steer.stats),
                peak_deg=math.degrees(max(abs(x[15]) for x in fs)),off_axis_s=sum(abs(x[15])>math.radians(35) for x in fs[:-1])/20,
                lost_s=sum(x[24]=='LOST' for x in fs[:-1])/20)

def simulate(k,i,s,ref,render=None):
    cond=m.plan()[i-1]
    p=dict(m.b.DEFAULT,**m.CONTROL)
    for key in ('rough','noise','pace'):p[key]=cond[key]
    m.b.worker_start(s,p,True,m.SYNC)
    t=m.b.trial
    t.p=dict(t.p,delay=cond['delay'])
    t.rng=m.np.random.default_rng(cond['seed'])
    obs=adaptive.install(t.bus)
    track=(recovery if k=='B' else rough_fusion).attach(t)
    steer=(steering.Steering if k=='B' else recovery.TurnSpeed)(t.bus)
    old=ref['frames'][s]
    fresh=False
    evidence=[]
    cached=0
    travel=0.
    for j in range(151):
        idx=t.i
        pose=[float(x) for x in t.pose()]
        check(idx==4*j,'timing')
        if not fresh and [round(v,6) for v in pose]!=old[idx][:13]:fresh=True
        if fresh:
            if render is None:return None
            det=render(k,i,s,idx,pose,travel)
        else:
            det=ref['detections'][s][j]
            cached+=1
        evidence.append(det)
        t.advance(det[1:])
        block=t.frames[idx:]
        travel+=sum(x[12] for x in block)*.05
        # Any change to a wheel request, body state or scan invalidates further reuse.
        if not fresh and any(x[:22]!=y[:22] or x[35]!=y[35] for x,y in zip(block,old[idx:idx+len(block)])):
            fresh=True
    return dict(frames=t.frames,detections=evidence,cached=cached,score=score(t,obs,track,steer))

def batch(i,k):
    ref=archive(MATCH[k],i)
    result={s:simulate(k,i,s,ref) for s in SCENES}
    return gzip.compress(m.encode(result),compresslevel=1)

STATE={'status':'checking','done':0,'items':[]}
JOB=None
IMAGE=None
LOCK=threading.Condition()
def render(k,i,s,idx,pose,travel):
    global JOB,IMAGE
    if not hasattr(render,'detector'):
        import openvino as ov
        compile0=ov.Core.compile_model
        def limited(self,*a,**kw):
            kw['config']=dict(kw.get('config') or {},INFERENCE_NUM_THREADS=4,ENABLE_CPU_PINNING=False)
            return compile0(self,*a,**kw)
        ov.Core.compile_model=limited
        render.detector=m.Detector()
        render.detector.model.model.overrides['conf']=m.CONF
    with LOCK:
        IMAGE=None
        JOB=dict(id=f'{k}-{i}-{s}-{idx}',pose=pose,travel=travel,condition=m.plan()[i-1])
        STATE['status']='camera'
        LOCK.wait_for(lambda:IMAGE is not None)
        jpg=IMAGE
        JOB=IMAGE=None
    det=render.detector
    boxes,centers=det.detect(jpg,idx*.05)
    check(det.model.model.predictor.args.conf==.25,'YOLO threshold')
    return [hashlib.sha256(jpg).hexdigest(),boxes,centers]

def compact(i,data):
    scores={k:{} for k in 'ABCD'}
    lines={k:{} for k in 'ABCD'}
    for k,z in data.items():
        for s in SCENES:
            if k in REF:
                a=z['summary']['scores'][s]
                fs=z['frames'][s]
                cached=None
            else:
                a=z[s]['score']
                fs=z[s]['frames']
                cached=z[s]['cached']
            check(len(fs)==601 and a['images']==151,'incomplete')
            scores[k][s]=dict(passed=a['passed'],rmse=a['rmse'],coverage=a['coverage'],lost_s=a['lost_s'],
                        peak_deg=a['peak_deg'],off_axis_s=a['off_axis_s'],hits=a['hits'],contact=a['contact'],
                        recovered=a['tracking'].get('confirmed_after_timeout',0),cached=cached)
            lines[k][s]=[[round(f[13]*1000),round(f[14]*1000),round(abs(f[15])*1800/math.pi),int(f[24]=='LOST')] for f in fs]
    return dict(condition=m.plan()[i-1],scores=scores),lines
def export(items):
    import io
    buf=io.StringIO()
    writer=csv.writer(buf)
    header=list(items[0]['scores']['A']['straight'])
    writer.writerow([*items[0]['condition'],'scene',*[k+'_'+name for k in 'ABCD' for name in header]])
    for r in items:
        for s in SCENES:writer.writerow([*r['condition'].values(),s,*[r['scores'][k][s][name] for k in 'ABCD' for name in header]])
    m.atomic(OUT/'paired.csv',buf.getvalue().encode('utf-8-sig'))
    m.atomic(OUT/'summary.json',m.encode(items))

def work():
    try:
        items=[]
        with ProcessPoolExecutor(2) as pool:
            for i in range(1,101):
                STATE.update(status='run',current=i)
                path=OUT/file(i)
                if path.exists():
                    result=gz(path)
                    check(result['condition']==m.plan()[i-1],'resume plan')
                    data=result['arms']
                else:
                    jobs={k:pool.submit(batch,i,k) for k in MATCH}
                    data={k:json.loads(gzip.decompress(j.result())) for k,j in jobs.items()}
                for k,d in MATCH.items():
                    data[d]=archive(d,i)
                    for s in SCENES:
                        if data[k][s] is None:
                            print('render',k,i,s,flush=True)
                            data[k][s]=simulate(k,i,s,data[d],render)
                if not path.exists():
                    m.atomic(path,gzip.compress(m.encode(dict(condition=m.plan()[i-1],arms={k:data[k] for k in MATCH})),compresslevel=2))
                row,lines=compact(i,data)
                m.atomic(OUT/f'plot{i}.json',m.encode(lines))
                items.append(row)
                export(items)
                STATE.update(done=i,items=items.copy(),status='run')
                print(i,[sum(z['passed'] for z in row['scores'][k].values()) for k in 'ABCD'],flush=True)
        STATE['status']='done'
    except Exception as exc:
        STATE.update(status='error',error=str(exc)[:160])
        traceback.print_exc()
class API(m.API):
    def do_GET(self):
        if self.headers.get('Host')!=m.URL[7:]:return self.send_error(403)
        name=m.urlsplit(self.path).path[1:]
        if name in ('','ablation.html'):return self.reply((HERE/'ablation.html').read_bytes(),'text/html; charset=utf-8')
        if name=='progress':
            v=STATE.copy()
            if self.path.endswith('?n='+str(v['done'])):v.pop('items')
            return self.reply(dict(v,job=JOB))
        if name.startswith('plot/') and name[5:].isdigit() and 1<=int(name[5:])<=STATE['done']:
            return self.reply((OUT/f'plot{int(name[5:])}.json').read_bytes())
        if name in ('paired.csv','summary.json','manifest.json') and (OUT/name).is_file():
            return self.reply((OUT/name).read_bytes(),'text/csv' if name.endswith('.csv') else 'application/json')
        if name in m.b.ASSETS or name in ('soil','camera.js'):return super().do_GET()
        return self.send_error(404)
    def do_POST(self):
        global IMAGE
        if self.headers.get('Host')!=m.URL[7:] or self.headers.get('Origin')!=m.URL or self.headers.get('Content-Type')!='image/jpeg':return self.send_error(403)
        size=int(self.headers.get('Content-Length','0'))
        if not 1000<size<650000:return self.send_error(400)
        raw=self.rfile.read(size)
        if not raw.startswith(b'\xff\xd8'):return self.send_error(400)
        with LOCK:
            if JOB and self.path=='/frame/'+JOB['id'] and IMAGE is None:
                IMAGE=raw
                LOCK.notify_all()
        return self.reply({})
if __name__=='__main__':
    cfg=setup()
    OUT.mkdir(exist_ok=True)
    if (OUT/'manifest.json').exists():check(read(OUT/'manifest.json')==cfg,'changed files')
    else:m.atomic(OUT/'manifest.json',m.encode(cfg))
    with ThreadingHTTPServer(('127.0.0.1',m.PORT),API) as server:
        print(m.URL,flush=True)
        if '--open' in sys.argv:webbrowser.open(m.URL)
        threading.Thread(target=work,daemon=True).start()
        server.serve_forever()

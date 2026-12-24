"""Matched N study. Three N feature pairs under the same scene conditions."""
import hashlib
import sys,webbrowser,gzip,json,io,csv,time,struct,traceback
from unittest.mock import patch
from matched_run import r as ref
from preview_run import c,m,HERE
import n_study as single
from n_pairs_plan import ARMS,Pair
from l_variants import BaselineScore
from l_study import metrics,summary,compact,read
PROOT=ref.prev.prev.OUT
ALL=('P',)+ARMS+single.ARMS+('N',)
OUT=HERE/'N_pairs100_verified'
m.BASE=OUT
m.PORT=8926
m.URL='http://127.0.0.1:8926'
SC=c.SCENES
SLOTS='t obs tracker steer guests tree travel records ev last scene'.split()

def protocol():
    base=single.protocol()
    assert base==c.h.read(single.OUT/'manifest.json')
    audit=c.h.read(single.OUT/'audit.json')
    assert len(audit['hashes'])==len(base['plan'])==100
    for k,v in audit['files'].items():assert m.digest(single.OUT/k)==v
    for i in range(1,101):
        assert m.digest(single.OUT/f'{i:03}.json.gz')==audit['hashes'][str(i)]
    return dict(base,variant='N full factorial on H+P',sources=['P archived',*ARMS,'A archived','G archived','C archived','N matched archived'],
        single_audit=m.digest(single.OUT/'audit.json'),pair_files={k:m.digest(HERE/k) for k in ('n_pairs_plan.py','n_pairs_verified.py')})
def older(i):
    pack=read(single.OUT,i)
    assert pack['condition']==c.plan()[i-1]
    return pack['records']
def baseline(i):
    return ref.raw(PROOT,i)

def init(scene,cond):
    global slots,base_track
    slots={};result={}
    for arm in ARMS:
        with patch.object(ref.planner,'LocalPlan',lambda t,s:Pair(t,s,arm)):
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
        assert c.tracker.planner.feature==arm and c.tracker.planner.arm=='P' and c.t.i==idx
        assert isinstance(c.tracker.mem,BaselineScore)
        z=ref.step(idx,image)
        if 'stats' in z:z['stats']['enabled']=arm
        slots[arm]=({k:getattr(c,k) for k in SLOTS},ref.trace,base_track._count)
        result[arm]=z
    return result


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
        if idx==0:
            self.control=read(ref.OUT,num)['detections']
        # The two scenes without a trunk have exactly the same camera poses
        # in every arm. Reject renderer changes before saving any partial run.
        for s in ('cross','twin'):
            if any(hashlib.sha256(img).hexdigest()!=self.control[s][idx//4][0] for img in images[s]):
                print('camera mismatch',num,idx,s,flush=True)
                self.reset()
                return dict(error=f'Camera mismatch #{num} frame {idx}. Restore original renderer and reload.')
        if idx==0:
            ref0=read(ref.OUT,num)['detections']
            if not all(hashlib.sha256(img).hexdigest()==ref0[s][0][0] for s in SC for img in images[s]):
                print('camera mismatch',num,flush=True)
                return dict(error='Camera mismatch. Restore original renderer and reload.')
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
        h=baseline(num)
        assert h['summary']['condition']==self.cond
        recs={};result={'P':summary(h),'N':summary(base)}
        for a in ARMS:
            scores={s:data[s][a].pop('stats') for s in SC}
            record=dict(summary=dict(condition=self.cond,scores=scores,passed=sum(z['passed'] for z in scores.values())),
                frames={s:data[s][a].pop('frames') for s in SC},detections={s:data[s][a].pop('detections') for s in SC})
            for s in SC:
                assert base['frames'][s][0][35]==record['frames'][s][0][35], 'initial scan mismatch'
                assert base['detections'][s][0]==record['detections'][s][0], 'initial camera mismatch'
            recs[a]=record
            result[a]=summary(record)
        for key,rec in older(num).items():
            assert rec['summary']['condition']==self.cond
            result[key]=summary(rec)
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
        name=m.urlsplit(self.path).path[1:] or 'n_pairs_verified.html'
        if name in ('n_pairs_verified.html','n_pairs_verified.js'):
            return self.reply((HERE/name).read_bytes(),'text/javascript' if name.endswith('js') else 'text/html; charset=utf-8')
        if name=='plan':return self.reply(c.plan())
        key,_,i=name.partition('/')
        if key in ('base','review') and i.isdigit() and 1<=int(i)<=100:
            i=int(i)
            g=dict(P=compact(baseline(i)),N=compact(read(ref.OUT,i)))
            g.update({a:compact(rec) for a,rec in older(i).items()})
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
        if not 44<n<12000000:return self.send_error(400)
        raw=self.rfile.read(n)
        num,idx,*sizes=struct.unpack_from('<11I',raw)
        if sum(sizes)+44!=n:return self.send_error(400)
        images={s:[] for s in SC};offset=44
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
    first=HERE/'N_pairs100'
    from shutil import copyfile
    if not (OUT/'manifest.json').exists():
        initial=c.h.read(first/'manifest.json')
        assert {k:v for k,v in initial.items() if k!='pair_files'}=={k:v for k,v in cfg.items() if k!='pair_files'}
        for k,d in initial['pair_files'].items():assert m.digest(HERE/k)==d
        OUT.mkdir(exist_ok=True)
        for i in range(1,5):
            original=first/f'{i:03}.json.gz'
            expected=read(ref.OUT,i)['detections']
            for rec in read(first,i)['records'].values():
                assert rec['summary']['condition']==cfg['plan'][i-1]
                for s in ('cross','twin'):
                    assert [d[0] for d in rec['detections'][s]]==[d[0] for d in expected[s]]
            copyfile(original,OUT/original.name)
            assert m.digest(original)==m.digest(OUT/original.name)
    class LocalServer(m.ThreadingHTTPServer):
        allow_reuse_address=False
        allow_reuse_port=False
    try:server=LocalServer(('127.0.0.1',m.PORT),API)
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






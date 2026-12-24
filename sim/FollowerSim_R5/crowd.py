"""Single designated target in three two-person scenes. No IDs on the sensor bus."""
import math, random, json, sys, hashlib, webbrowser, csv, io, gzip
from math import sin,cos,atan2,hypot,pi
import holdout as h
import engine, physics as ph
m=h.m
HERE=h.HERE
OUT=HERE/'crowd100'
N=100
MASTER=883074520677
SCENES=['cross','twin','tree']
m.PORT=8907
m.URL='http://127.0.0.1:8907'
m.BASE=OUT
original=m.initialize
def plan():
    r=random.Random(MASTER)
    rows=[]
    for j in range(100):
        rows.append(dict(round=j+1,pace=round(r.uniform(.4,.7),4),rough=r.randint(12,40),
            light=round(r.uniform(.65,1.35),4),delay=r.choice([.1,.15,.2,.25,.3]),
            noise=round(r.uniform(.005,.025),6),seed=r.randrange(1,2**32),
            side=r.choice([-1,1]),event=r.randint(95,135)/10,offset=round(r.uniform(.51,.69),4),
            lateral=round(r.uniform(.78,1.14),4),radius=round(r.uniform(.18,.22),4)))
    return rows
def protocol():
    prev=h.manifest()
    assert prev==h.read(h.OUT/'manifest.json')
    excluded=set(prev['excluded']+[prev['master']]+[v['seed'] for v in prev['plan']])
    assert len({x['seed'] for x in plan()}-excluded)==N
    return dict(plan=plan(),scenes=SCENES,master=MASTER,prior=m.digest(h.OUT/'manifest.json'),
                params=prev['params'],goals=m.GOAL,sync=m.SYNC,conf=.25,variant=prev['arms']['B'],
                columns=m.b.COLUMNS+['other_xy','trunk_xyr','updates_cx_range_label','id','occluded','overlap'],
                files={k:m.digest(HERE/k) for k in ('crowd.py','crowd_camera.js','monte.py','bench.py')})
def clamp(x,a,b):return min(b,max(a,x))
def trajectory(s,c):
    p=c['pace']
    side=c['side']
    tau=c['event']
    x0=1.246+p*(tau-1)
    tree=[x0-.47,side*.445,c['radius']] if s=='tree' else None
    points=[]
    for j in range(602):
        t=j/20
        dt=t-tau
        x=1.246+p*clamp(t-1,0,23)
        y=0.
        if s=='cross':
            # Diagonal crossing in front, continuous longitudinal clearance.
            a=x-c['offset']
            b=-side*clamp(dt*c['lateral'],-1.56,1.56)
        elif s=='twin':
            # A similar walker approaches, overtakes and separates.
            a=x+clamp(dt*.215,-.73,.94)
            b=side*(c['offset']+.99*clamp((abs(dt)-2.1)/2.4,0,1))
        else:
            # Target steps across behind a fixed trunk, then resumes down the row.
            shift=clamp(x-x0,0,1.03)
            x-=shift
            y=side*shift
            a=x0+clamp((dt-.55)*p,-1.1,6.2)
            b=-side*(c['offset']+.9*clamp((abs(dt-1.4)-1.65)/1.9,0,1))
        points.append((x,y,a,b))
    path=[];guests=[];walk=.38;head=gh=0.
    for i,((x,y,a,b),(xx,yy,aa,bb)) in enumerate(zip(points,points[1:])):
        v=hypot(xx-x,yy-y)
        if v>1e-8:head=atan2(yy-y,xx-x)
        if hypot(aa-a,bb-b)>1e-8:gh=atan2(bb-b,aa-a)
        path.append((x,y,head,20*v))
        guests.append([a,b,gh,walk])
        walk+=hypot(aa-a,bb-b)
        assert hypot(a-x,b-y)>.4
        if tree:assert min(hypot(a-tree[0],b-tree[1]),hypot(x-tree[0],y-tree[1]))>tree[2]+.2
    return path,guests,tree

def scan(d,tx,ty,amp,noise,rng):
    # Compute nearest surface for every beam before applying a single noise draw.
    np=ph.np
    rr=np.array(ph.scan(d,tx,ty,amp,0,np.random.default_rng(0)))
    rot=d.xmat[1].reshape(3,3)
    x,y,z=d.qpos[:3]+rot@np.array([.226,0,.715])
    dx,dy,dz=rot@ph.vectors
    for sx,sy,r,height in [[*guests[t.i][:2],.2,1.72]]+([tree+[2.6]] if tree else []):
        u=sx-x;v=sy-y;b=u*dx+v*dy;a=1-dz**2
        disc=r*r*a-(u*dy-v*dx)**2
        depth=(b-np.sqrt(np.maximum(0,disc)))/a
        base=ph.ground(sx,sy,amp)
        hit=(disc>=0)&(depth>0)&(depth<rr)&(z+depth*dz>base)&(z+depth*dz<base+height)
        rr[hit]=depth[hit]
    ok=np.isfinite(rr)
    rr[ok]+=rng.normal(0,noise,np.count_nonzero(ok))
    return rr.tolist()

def shot():
    return dict(pose=[float(a) for a in t.pose()],guest=guests[t.i],tree=tree,travel=travel) if t.i<601 else {}
def init(s,c):
    global t,obs,tracker,steer,guests,tree,travel,records,ev,last,scene
    original('straight',c)
    scene=s
    t=m.b.trial
    t.route,guests,tree=trajectory(s,c)
    engine.scan=scan
    obs=h.adaptive.install(t.bus)
    tracker=h.recovery.attach(t)
    steer=h.steering.Steering(t.bus)
    travel=0.
    records={};ev=[];last=(-99,'-')
    send=t.bus.send
    def record(topic,msg):
        if topic=='/target_fused_prob':
            records.setdefault(t.i,[]).append([msg.data[0],msg.data[2]])
        send(topic,msg)
    t.bus.send=record
    return shot()

def label(f,cx,r):
    # Decode only the published target. Compare against ground truth after inference.
    yaw=f[8]
    q=yaw+atan2(320-cx,320/math.tan(math.radians(35)))
    x=f[1]+.226*cos(yaw);y=f[2]+.226*sin(yaw)
    cand=[('T',*f[9:11],.2),('D',*f[36],.2)]
    if f[37]:cand.append(('O',*f[37]))
    ds=sorted((hypot(x+(r+rad)*cos(q)-a,y+(r+rad)*sin(q)-b),k) for k,a,b,rad in cand)
    return ds[0][1] if ds[0][0]<=.30 and ds[1][0]-ds[0][0]>=.10 else '?'
def checks(f):
    # Centre line blocked in top view, and approximate chassis footprint overlap.
    x,y=f[1:3];ca,sa=cos(f[8]),sin(f[8])
    ox=x+.204*ca;oy=y+.204*sa
    u=f[9]-ox;v=f[10]-oy
    masked=False;collision=False
    for a,b,r in [[*f[36],.2]]+([f[37]] if f[37] else []):
        w=((a-ox)*u+(b-oy)*v)/max(u*u+v*v,1e-9)
        if 0<w<1 and hypot(a-ox-w*u,b-oy-w*v)<r:masked=True
        dx=abs((a-x)*ca+(b-y)*sa);dy=abs((b-y)*ca-(a-x)*sa)
        if hypot(max(0,dx-.25),max(0,dy-.24))<=r:collision=True
    return masked,collision

def metric(fs):
    updates=[u[2] for f in fs for u in f[38]]
    ids=[x for x in updates if x in ('T','D')]
    switches=sum(a=='T' and b=='D' for a,b in zip(ids,ids[1:]))
    back=sum(a=='D' and b=='T' for a,b in zip(ids,ids[1:]))
    counts=lambda tag:sum(f[39]==tag for f in fs[:-1])
    return dict(switches=switches,returns=back,wrong='D' in ids,wrong_first=ids[:1]==['D'],
        correct_pct=counts('T')/6,wrong_s=counts('D')/20,unknown_s=counts('?')/20,object_s=counts('O')/20,
        absent_s=counts('-')/20,blocked_s=sum(f[40] for f in fs[:-1])/20,
        final=fs[-1][39],overlap=any(f[41] for f in fs),multi_images=sum(len(f[34])>=2 for f in fs[::4]),
        first_wrong=next((f[0] for f in fs if any(u[2]=='D' for u in f[38])),None))
def mini(f):
    return [f[0],f[13],f[24],f[39],f[40],f[1],f[2],f[8],f[9],f[10],*f[36],f[37],[u[2] for u in f[38]],f[41]]
def step(idx,jpg):
    global travel,last
    assert idx==t.i
    boxes,centers=m.detector.detect(jpg,idx*.05)
    assert m.detector.model.model.predictor.args.conf==.25
    ev.append([hashlib.sha256(jpg).hexdigest(),boxes,centers])
    t.advance((boxes,centers))
    fs=t.frames[idx:]
    for i,f in enumerate(fs,idx):
        f.extend([guests[i][:2],tree,records.get(i,[])])
        for u in f[38]:
            u.append(label(f,*u))
            last=(i,u[2])
        f.extend([last[1] if i-last[0]<=7 else '-',*checks(f)])
        assert bool(f[32])==bool(f[38])
    travel+=sum(f[12] for f in fs)*.05
    data=dict(**shot(),boxes=boxes,rows=[mini(f) for f in fs])
    if t.i==601:
        z=h.score(t,obs,tracker,steer)
        h.validate_calls(z)
        assert len(ev)==151 and z['fused']==sum(len(f[38]) for f in t.frames)
        z.update(metric(t.frames))
        z['follow']=z['passed']
        if z['wrong']:z['reasons'].append('wrong_id')
        if z['correct_pct']<85:z['reasons'].append('id_coverage')
        if z['final']!='T':z['reasons'].append('end_id')
        if z['overlap']:z['reasons'].append('overlap')
        z['passed']=not z['reasons']
        data.update(stats=z,frames=t.frames,detections=ev)
    return data

FIELDS='passed follow switches returns wrong wrong_first first_wrong correct_pct wrong_s unknown_s object_s absent_s final blocked_s multi_images lost_s overlap contact coverage rmse fused hits'.split()
def save(history):
    b=io.StringIO()
    w=csv.writer(b)
    keys=list(plan()[0])
    w.writerow(['scene',*keys,*FIELDS,'reasons'])
    for row in history:
        for s,z in row['scores'].items():
            w.writerow([s,*[row['condition'][k] for k in keys],*[z[k] for k in FIELDS],'+'.join(z['reasons'])])
    m.atomic(OUT/'summary.json',m.encode(history))
    m.atomic(OUT/'results.csv',b.getvalue().encode('utf-8-sig'))

class API(m.API):
    def do_POST(self):
        import struct,traceback
        if self.path!='/step':return super().do_POST()
        if self.headers.get('Host')!=m.URL[7:] or self.headers.get('Origin')!=m.URL or self.headers.get('Content-Type')!='application/octet-stream':return self.send_error(403)
        n=int(self.headers.get('Content-Length','0'))
        if not 20<n<2000000:return self.send_error(400)
        raw=self.rfile.read(n)
        num,idx,*sizes=struct.unpack_from('<5I',raw)
        if sum(sizes)+20!=n:return self.send_error(400)
        images={};i=20
        for s,k in zip(SCENES,sizes):
            images[s]=raw[i:i+k];i+=k
            if k<1000 or not images[s].startswith(b'\xff\xd8'):return self.send_error(400)
        with m.lock:
            try:res=m.run.step(num,idx,images)
            except Exception as e:
                traceback.print_exc()
                m.run.error=str(e)[:200] or type(e).__name__
                return self.reply(dict(error=m.run.error),status=400)
        self.reply(res)
    def do_GET(self):
        if self.headers.get('Host')!=m.URL[7:]:return self.send_error(403)
        name=m.urlsplit(self.path).path[1:] or 'crowd.html'
        if name in ('crowd.html','crowd.js'):
            return self.reply((HERE/name).read_bytes(),'text/javascript' if name.endswith('js') else 'text/html; charset=utf-8')
        if name=='camera.js':
            return self.reply((m.b.R4/'web/world.js').read_bytes()+b'\n'+(HERE/'crowd_camera.js').read_bytes(),'text/javascript')
        if name.startswith('round/') and name[6:].isdigit() and 1<=int(name[6:])<=len(m.run.history):
            rec=json.loads(gzip.decompress((OUT/f'{int(name[6:]):03}.json.gz').read_bytes()))
            return self.reply({s:[mini(f) for f in fs] for s,fs in rec['frames'].items()})
        if name in ('mc.js','mc.html'):return self.send_error(404)
        return super().do_GET()

def main():
    try:server=m.ThreadingHTTPServer(('127.0.0.1',m.PORT),API)
    except OSError:
        from urllib.request import urlopen
        if '--open' not in sys.argv:raise
        assert json.load(urlopen(m.URL+'/manifest.json',timeout=5))==protocol()
        return webbrowser.open(m.URL)
    cfg=protocol()
    m.ORDER=SCENES
    m.manifest=lambda:cfg
    m.initialize=init;m.advance=step;m.save_summary=save
    m.run=m.Run()
    print(m.URL,len(m.run.history),flush=True)
    if '--open' in sys.argv:webbrowser.open(m.URL)
    try:server.serve_forever()
    finally:
        for worker in m.run.pools.values():worker.shutdown()
        server.server_close()
if __name__=='__main__':main()

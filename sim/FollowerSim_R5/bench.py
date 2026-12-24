"""Local-only FollowerSim bench. R4 owns the simulation and perception code."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import urlsplit
import sys, json, secrets, base64, gzip, traceback

HERE = Path(__file__).resolve().parent
R4 = HERE.parent / 'FollowerSim_R4'
sys.path.insert(0, str(R4))
sys.dont_write_bytecode = True
from engine import DEFAULT, Trial, validate
from physics import H

TUNING = '--yolo-lab' in sys.argv
PORT = 8897 if TUNING else 8896
URL = f'http://127.0.0.1:{PORT}'
SCENES = ('slalom', 'straight', 'stop', 'bend', 'loss')
ASSETS = {'world.js','robot.bin','three.js','orbit.js','THREE-LICENSE.txt',
          'walker.glb','GLTFLoader.js','BufferGeometryUtils.js'}
COLUMNS = ('t x y z qw qx qy qz yaw person_x person_y heading pace gap_m speed_mps '
           'bearing_rad cmd_v cmd_w left_rad right_rad left_set_mps right_set_mps '
           'seen fused_range_m state armL_rad armR_rad travelL_mm travelR_mm roll_deg '
           'p_fused yolo_conf new_fused scan_hits boxes ranges').split()

def evaluate(frames, p, goals):
    errors = [abs(f[13] - p['gap']) for f in frames]
    band = sum(e <= goals['tol'] + 1e-9 for e in errors) * 100 / len(errors)
    rms = (sum(e*e for e in errors) / len(errors))**.5
    reasons = []
    if band < goals['band']: reasons.append('band')
    if rms > goals['rmse']: reasons.append('rmse')
    if any(f[24] == 'CONTACT' for f in frames): reasons.append('contact')
    if not any(f[32] for f in frames): reasons.append('fusion')
    if len(frames) != 601 or frames[-1][0] != 30: reasons.append('incomplete')
    return dict(coverage=band, rmse=rms, passed=not reasons, reasons=reasons)

def propose(history):
    # Same candidate for every route. Keep motion limits and sensor inputs fixed.
    if not history: return DEFAULT.copy()
    best = min(history, key=lambda r: (-r['passed'], r['worst'], -r['coverage']))
    p = best['p'].copy()
    n = len(history)
    if n == 1:
        p.update(gain=1.3, turn=2.8, brake=min(1.,p['accel']))
    else:
        options = [dict(speed=1.,gain=1.2), dict(turn=3.5,ff=1.35),
                   dict(gain=.95,ff=1.6), dict(turn=2.1,gain=1.8),
                   dict(speed=.95,turn=3.1,ff=.8),dict(gain=1.1,turn=3.8),
                   dict(gain=1.6,turn=3.2,ff=1.5),dict(speed=1.,gain=1.,turn=2.2),
                   dict(gain=.8,turn=3.,ff=1.7),dict(gain=1.4,turn=2.4,ff=1.15)]
        p.update(options[n-2])
        p['brake'] = min(1.,p['accel'])
    return p

def worker_start(scene, p, full, sync_config=None):
    global trial
    if sync_config:
        from pipeline import Bus, Sync
        from unittest.mock import patch
        original = Bus.node
        def configured(bus, cls, cfg):
            if cls is Sync:
                cfg = dict(cfg, **sync_config)
            return original(bus, cls, cfg)
        with patch.object(Bus, 'node', configured):
            trial = Trial(scene,p,full)
        assert all(trial.bus.sync.config[k]==v for k,v in sync_config.items())
    else:
        trial = Trial(scene, p, full)
    return [float(x) for x in trial.pose()]

def worker_step(index, detection):
    if trial.i != index: raise ValueError('Frame mismatch')
    for _ in range(1 if trial.full else 3):
        trial.advance(detection)
        if trial.i > 600: break
    out = dict(rows=trial.frames[index:])
    if trial.i > 600:
        out['stats'] = trial.result()['score']
    elif trial.full:
        out['pose'] = [float(x) for x in trial.pose()]
    return out

pools = []
detector = None
lock = Lock()
session = None

class Suite:
    def __init__(self, req):
        self.scenes = req['scenes']
        if not (isinstance(self.scenes,list) and 1 <= len(self.scenes) <= 5
                and all(s in SCENES for s in self.scenes) and len(set(self.scenes))==len(self.scenes)):
            raise ValueError('Invalid scenes')
        self.g = req['goals']
        for key, lo, hi in [('gap',.5,2.2),('tol',.05,.6),('rmse',.05,2),('band',1,100),('rounds',1,12)]:
            if type(self.g[key]) not in (int,float) or not lo <= self.g[key] <= hi:
                raise ValueError(key)
        if type(self.g['rounds']) != int: raise ValueError('rounds')
        self.full = req.get('full') is True
        self.lab = TUNING and self.full
        if self.lab:
            self.archive = HERE/'experiments'/secrets.token_hex(6)
            self.archive.mkdir(parents=True)
        self.history = []
        self.token = secrets.token_hex(16)
        self.index = 0
        self.complete = False
        while len(pools) < len(self.scenes):
            pools.append(ProcessPoolExecutor(max_workers=1))

    def begin(self):
        self.p = propose(self.history)
        self.sync = {}
        if self.lab:
            profiles=json.loads((HERE/'profiles.json').read_text(encoding='utf-8'))
            profile=profiles[len(self.history)%len(profiles)]
            self.p=DEFAULT.copy()
            for k,v in profile['control'].items():
                if k not in ('gain','turn','ff','speed','brake') or (k=='brake' and v>self.p['accel']):
                    raise ValueError(k)
                self.p[k]=v
            self.sync=dict(lidar_edge_deg=profile['edge'],lidar_track_after_s=profile['after'])
            if not (0<=self.sync['lidar_edge_deg']<=35 and .1<=self.sync['lidar_track_after_s']<=.3):
                raise ValueError('Invalid tracking parameters')
            self.conf=profile.get('conf',.25)
            if not .1<=self.conf<=.5: raise ValueError('conf')
            self.audit={s:[] for s in self.scenes}
        self.p['gap'] = self.g['gap']
        validate(self.scenes[0], self.p)
        self.frames = {s:[] for s in self.scenes}
        jobs = {s:w.submit(worker_start,s,self.p,self.full,self.sync) for s,w in zip(self.scenes,pools)}
        self.index = 0
        return dict(token=self.token, p=self.p, poses={s:j.result() for s,j in jobs.items()},
                    round=len(self.history)+1, index=0, sync=self.sync,conf=getattr(self,'conf',None))

    def step(self,req):
        global detector
        if (self.complete or req['token'] != self.token or req['index'] != self.index
                or req['round'] != len(self.history)+1):
            raise ValueError('Session or frame changed. Start a new run.')
        data = dict.fromkeys(self.scenes)
        if self.full:
            from pipeline import Detector
            if detector is None: detector = Detector()
            if self.lab: detector.model.model.overrides['conf']=self.conf
            for s in self.scenes:
                jpg = base64.b64decode(req['images'][s],validate=True)
                if len(jpg)>650000: raise ValueError('Oversize image')
                data[s] = detector.detect(jpg,self.index*.05)
                if self.lab:
                    import hashlib
                    self.audit[s].append(dict(t=self.index*.05,sha256=hashlib.sha256(jpg).hexdigest(),
                                              boxes=data[s][0],centroids=data[s][1]))
        jobs = {s:w.submit(worker_step,self.index,data[s]) for s,w in zip(self.scenes,pools)}
        updates = {s:j.result() for s,j in jobs.items()}
        for s in self.scenes: self.frames[s].extend(updates[s]['rows'])
        self.index = len(self.frames[self.scenes[0]])
        reply = dict(updates=updates,index=self.index)
        if self.index == 601:
            results = {s:{**updates[s]['stats'], **evaluate(f,self.p,self.g)}
                       for s,f in self.frames.items()}
            row = dict(p=self.p, results=results, passed=sum(v['passed'] for v in results.values()),
                       worst=max(v['rmse'] for v in results.values()),
                       coverage=min(v['coverage'] for v in results.values()))
            self.history.append(row)
            if self.lab:
                row.update(sync=self.sync,conf=self.conf)
                record=dict(engine='R5',source='R4 YOLOv8n OpenVINO CPU + LiDAR',full=True,
                            scenes=self.scenes,goals=self.g,seed=42,columns=COLUMNS,round=len(self.history),
                            result=row,frames=self.frames,detections=self.audit)
                dest=self.archive/f'round-{len(self.history)}.json.gz'
                dest.write_bytes(gzip.compress(json.dumps(record,allow_nan=False,separators=(',',':')).encode(),3))
                print(dest,row['passed'],row['worst'],flush=True)
            self.complete = row['passed']==len(self.scenes) or len(self.history)>=self.g['rounds']
            reply.update(result=row, complete=self.complete)
            if not self.complete: reply['next'] = self.begin()
        return reply

class API(BaseHTTPRequestHandler):
    def reply(self, obj, mime='application/json', status=200):
        raw = obj if isinstance(obj,bytes) else json.dumps(obj,separators=(',',':'),allow_nan=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        try: self.wfile.write(raw)
        except ConnectionError: pass
    def do_GET(self):
        name = urlsplit(self.path).path[1:] or 'index.html'
        if name == 'soil': return self.reply(H.tobytes(),'application/octet-stream')
        if name == 'info': return self.reply(dict(app='FollowerSim R5', columns=COLUMNS, p=DEFAULT,lab=TUNING))
        if name == 'reference':
            ref = json.loads(gzip.decompress((R4/'web'/'reference.json.gz').read_bytes()))
            ref.pop('pics',None)
            return self.reply(ref)
        if name in ASSETS: path = R4/'web'/name
        elif name in ('index.html','app.js','style.css'): path = HERE/name
        else: return self.send_error(404)
        self.reply(path.read_bytes(),{'.js':'text/javascript','.css':'text/css',
                   '.html':'text/html; charset=utf-8'}.get(path.suffix,'application/octet-stream'))
    def do_POST(self):
        global session
        if (self.path not in ('/start','/step') or self.headers.get('Host') != URL[7:]
            or self.headers.get('Origin',URL) != URL or self.headers.get('Content-Type')!='application/json'):
            return self.send_error(403)
        try:
            n = int(self.headers.get('Content-Length',0))
            if not 0<n<=4500000: raise ValueError('Invalid request size')
            req = json.loads(self.rfile.read(n))
            with lock:
                if self.path=='/start':
                    session = Suite(req)
                    result = session.begin()
                else: result = session.step(req)
            self.reply(result)
        except Exception as err:
            traceback.print_exc()
            self.reply(dict(error=str(err)[:180] or 'Run failed'),status=400)
    def log_message(self,*a): pass

if __name__ == '__main__':
    import webbrowser
    try: server = ThreadingHTTPServer(('127.0.0.1',PORT),API)
    except OSError:
        if '--open' not in sys.argv: raise
        from urllib.request import urlopen
        with urlopen(URL+'/info',timeout=3) as r:
            if json.load(r)['app'] != 'FollowerSim R5': raise
        webbrowser.open(URL)
    else:
        print(URL,flush=True)
        if '--open' in sys.argv: webbrowser.open(URL)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
        finally:
            server.server_close()
            for pool in pools: pool.shutdown()

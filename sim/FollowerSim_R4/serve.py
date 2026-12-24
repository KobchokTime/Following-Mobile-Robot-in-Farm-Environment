from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from engine import ROOT,run,DEFAULT,Trial
from pipeline import Detector
from physics import H
import base64,gzip,csv
reference=ROOT/'web'/'reference.json.gz'
def save_demo(res,frames):
    out=ROOT/'reference.csv'
    with out.open('w',newline='',encoding='utf-8') as dest:
        w=csv.writer(dest)
        w.writerow('t,x,y,z,qw,qx,qy,qz,yaw,person_x,person_y,heading,pace,gap_m,speed_mps,bearing_rad,cmd_v,cmd_w,left_rad,right_rad,left_set_mps,right_set_mps,seen,fused_range_m,state,armL_rad,armR_rad,travelL_mm,travelR_mm,roll_deg,p_fused,yolo_conf,new_fused,scan_hits'.split(','))
        w.writerows(r[:34] for r in res['frames'])
    print('Reference',res['score'],flush=True)
    reference.write_bytes(gzip.compress(json.dumps(dict(**res,pics=frames),allow_nan=False,separators=(',',':')).encode(),compresslevel=3))
import secrets,traceback
detector=None
job=None
token=None
from urllib.parse import urlsplit
from threading import Lock
import json,mimetypes,sys
port=int(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1].isdigit() else 8895
lock=Lock()
class API(BaseHTTPRequestHandler):
    def reply(self,b,ct='application/json',status=200):
        self.send_response(status)
        self.send_header('Content-Type',ct)
        self.send_header('Content-Length',str(len(b)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers()
        try:self.wfile.write(b)
        except (ConnectionResetError, BrokenPipeError,ConnectionAbortedError):pass
    def do_GET(self):
        name=urlsplit(self.path).path[1:] or 'index.html'
        if name=='demo':
            if not reference.exists():return self.reply(b'null')
            return self.reply(gzip.decompress(reference.read_bytes()))
        if name=='soil':return self.reply(H.tobytes(),'application/octet-stream')
        if name=='defaults':return self.reply(json.dumps(DEFAULT).encode())
        if name not in ('index.html','app.js','style.css','world.js','robot.bin','three.js','orbit.js','THREE-LICENSE.txt','walker.glb','GLTFLoader.js','BufferGeometryUtils.js'):return self.send_error(404)
        path=ROOT/'web'/name
        self.reply(path.read_bytes(),'text/javascript' if name.endswith('.js') else mimetypes.guess_type(name)[0] or 'application/octet-stream')
    def do_POST(self):
        global job,token,detector
        jpeg=self.path=='/camera'
        if self.path not in ('/simulate','/begin','/camera') or self.headers.get('Content-Type')!=('image/jpeg' if jpeg else 'application/json') or self.headers.get('Host') not in (f'127.0.0.1:{port}',f'localhost:{port}'):return self.send_error(403)
        try:
            n=int(self.headers.get('Content-Length',0))
            if jpeg:
                if not 0<n<650000:raise ValueError()
                data=self.rfile.read(n)
                with lock:
                    if job is None or token!=self.headers.get('X-Run') or job.i!=int(self.headers.get('X-Step','-1')):raise ValueError()
                    if detector is None:detector=Detector()
                    boxes,centroids=detector.detect(data,job.i*.05)
                    if job.capture:job.pics.append(base64.b64encode(data).decode('ascii'))
                    job.advance((boxes,centroids))
                    if job.i>600:
                        res=job.result()
                        if job.capture:save_demo(res,job.pics)
                        job=None
                    else:
                        res=dict(pose=job.pose(),i=job.i,boxes=boxes,fused=job.bus.nf,hits=job.nhit)
                return self.reply(json.dumps(res,separators=(',',':'),allow_nan=False).encode())
            if not 0<n<2048:raise ValueError()
            req=json.loads(self.rfile.read(n))
            with lock:
                if self.path=='/begin':
                    job=Trial(req['scene'],req['p'],True);token=secrets.token_hex(12)
                    job.capture='--capture-reference' in sys.argv and not reference.exists() and job.scene=='slalom' and job.p==DEFAULT
                    job.pics=[]
                    res=dict(pose=job.pose(),token=token,i=0)
                else:res=run(req['scene'],req['p'])
            self.reply(json.dumps(res,separators=(',',':'),allow_nan=False).encode())
        except Exception as err:
            traceback.print_exc()
            self.reply(json.dumps(dict(error=str(err)[:200] or 'Invalid request')).encode(),status=400)
    def log_message(self,*args):pass
if __name__=='__main__':
    url=f'http://127.0.0.1:{port}/'
    import webbrowser
    try:
        server=ThreadingHTTPServer(('127.0.0.1',port),API)
    except OSError:
        if '--open' not in sys.argv: raise
        from urllib.request import urlopen
        with urlopen(url+'defaults',timeout=2) as response:
            if json.load(response)!=DEFAULT: raise
        webbrowser.open(url)
        sys.exit(0)
    print('R4',url,flush=True)
    if '--open' in sys.argv: webbrowser.open(url)
    server.serve_forever()

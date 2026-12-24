"""Independent secondary check for S ablation with exactly one tree camera per epoch."""
from s_study import m,full,c,r,scenes,initialize,advance,OUT,protocol,raw
import sys,webbrowser,gzip,threading
import l_study_audit
DEST=OUT.parent/'identityRICT100'/'repeat_camera'
def step(key,j,image):
    item=advance(key,j,image)
    if 'stats' not in item:return {k:item[k] for k in ('pose','travel','guest','tree')}
    return item
class Run(m.Run):
    def __init__(self):
        self.cfg={'plan':[c.plan()[i-1] for a,i in CASES]}
        self.history=[]
        self.pools={s:m.ProcessPoolExecutor(max_workers=1) for s in scenes}
        self.paused=False;self.error=''
        self.reset()
    def reset(self):
        self.data={};self.idx=0;self.seconds=0.;self.series={}
        self.cond=self.cfg['plan'][len(self.history)] if len(self.history)<len(CASES) else None
    def start(self):
        if self.cond and not self.data and not self.error:
            self.arm=CASES[len(self.history)][0]
            self.data=self.submit(initialize,{s:(self.arm+s,self.cond) for s in scenes})
    def step(self,num,idx,images):
        if not self.cond or self.cond['round']!=num or self.idx!=idx:return dict(resync=True)
        data=self.submit(step,{s:(self.arm+s,idx,images[s]) for s in scenes})
        self.idx=min(idx+4,601)
        if self.idx<601:
            self.data=data
            return self.view()
        ref=c.h.read(DEST.parent/'summary.json')[num-1]
        import json
        ref=json.loads(gzip.decompress((DEST.parent/f'{num:03}.json.gz').read_bytes()))
        previous=raw(num)['records'][self.arm]
        scores={s:data[s]['stats'] for s in scenes}
        assert self.cond==ref['summary']['condition']==previous['summary']['condition']
        record=dict(summary=dict(condition=self.cond,scores=scores),
                    frames={s:data[s]['frames'] for s in scenes},detections={s:data[s]['detections'] for s in scenes})
        l_study_audit.check(num,record['summary'],record)
        same={s:sum(x[0]==y[0] for x,y in zip(record['detections'][s],ref['detections'][s])) for s in scenes}
        deltas={s:[k for k,v in full.light(scores[s]).items() if v!=previous['summary']['scores'][s][k]] for s in scenes}
        row=dict(arm=self.arm,round=num,same_jpg=same,changed=deltas,same_drive=all(
            x[16:18]==y[16:18] for x,y in zip(record['frames']['tree'],previous['frames']['tree'])))
        print(row,flush=True)
        m.atomic(DEST/f'{self.arm}{num:03}.json.gz',gzip.compress(m.encode(record),compresslevel=2))
        self.history.append(row)
        m.atomic(DEST/'summary.json',m.encode(self.history))
        self.reset()
        if self.cond:self.start()
        return self.view()
class API(c.API):
    def do_GET(self):
        if self.headers.get('Host')!=m.URL[7:]:return self.send_error(403)
        if self.path=='/':
            return self.reply(b"""<!doctype html><html><meta charset="utf-8"><title>S-C and T camera verification</title>
<script type="importmap">{"imports":{"three":"./three.js"}}</script>
<body style="background:#091420;color:#99f4df;font:20px system-ui;margin:5%">
<div id="scene" style="display:none"></div><h2>S ablation / camera verification</h2><p id="msg">Loading...</p>
<script type="module">
import * as camera from './camera.js'
const msg=document.getElementById('msg')
try{
 let st=await (await fetch('/state')).json(),last=0
 await camera.setup()
 while(st.condition&&!st.error){
   let c=st.condition
   if(st.index===0){last=c.round;camera.terrain(c.rough);camera.light(c.light)}
   msg.textContent='Trial '+(st.done+1)+' / camera check    #'+last+'   '+(st.index/20).toFixed(1)+' s'
   const pics=await Promise.all(['cross','twin','tree'].map(s=>camera.snap(s,st.live[s])))
   st=await (await fetch('/step',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:new Blob([new Uint32Array([last,st.index,...pics.map(p=>p.size)]),...pics])})).json()
   if(st.resync)st=await (await fetch('/state')).json()
 }
 if(st.error)throw Error(st.error)
 location.replace('http://127.0.0.1:8938/#62')
}catch(e){msg.textContent=e.message}
</script></body></html>""",'text/html; charset=utf-8')
        if self.path[1:] in ('state','camera.js','soil') or self.path[1:] in m.b.ASSETS:return super().do_GET()
        self.send_error(404)
    def do_POST(self):
        if self.path!='/step':return self.send_error(404)
        super().do_POST()
        if not m.run.cond:threading.Thread(target=self.server.shutdown).start()
if __name__=='__main__':
    assert protocol()==c.h.read(OUT/'manifest.json')
    changes=c.h.read(DEST.parent/'paired.json')['summary']['pairs']['C']
    CASES=[('C',i) for i in changes['prior_image_diff']]
    print('Cases',CASES,flush=True)
    if not CASES:sys.exit()
    DEST.mkdir(exist_ok=True)
    m.PORT=8939;m.URL='http://127.0.0.1:8939'
    m.ORDER=scenes
    server=m.ThreadingHTTPServer(('127.0.0.1',8939),API)
    m.run=Run()
    if '--open' in sys.argv:webbrowser.open(m.URL)
    try:server.serve_forever()
    finally:
        for p in m.run.pools.values():p.shutdown()
        server.server_close()

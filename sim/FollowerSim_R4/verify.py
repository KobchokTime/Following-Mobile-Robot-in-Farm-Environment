"""Offline regression of the R4 example. No external ROS process."""
from engine import run,Trial,ROOT,DEFAULT
from pipeline import Detector,np
import json,base64,gzip,math,csv
ref=json.loads(gzip.decompress((ROOT/'web/reference.json.gz').read_bytes()))
assert ref['full'] and ref['p']==DEFAULT and len(ref['frames'])==601 and len(ref['pics'])==151
detector=Detector()
blank=detector.cv.imencode('.jpg',np.zeros((480,640,3),np.uint8))[1].tobytes()
assert detector.detect(blank,0)==([],[])
dead=Trial('slalom',DEFAULT,True)
for i in range(25):dead.advance(([],[]))
assert dead.bus.nf==0 and all(f[16]==f[17]==0 for f in dead.frames)
print('Blank and missing detections: no synthetic fallback.')
sim=Trial('slalom',DEFAULT,True)
for i,jpg in enumerate(ref['pics']):
    boxes,c=detector.detect(base64.b64decode(jpg),i*.2)
    sim.advance((boxes,c))
out=sim.result()
print('Recorded image replay',out['score'])
print('Frames with identical boxes',sum(a[34]==b[34] for a,b in zip(out['frames'][::4],ref['frames'][::4])))
assert out['score']['fused']>0 and out['score']['hits']>0
assert all(a[34]==b[34] for a,b in zip(out['frames'],ref['frames'])), "Detector differs from reference, check CPU and OpenVINO version"
assert out['frames']==ref['frames'], "Check physics platform or pipeline version"
assert any(abs(f[14])>.2 for f in out['frames'])
assert any(f[33]>0 for f in out['frames'])
rows=[]
for scene,settings in [('slalom',{'rough':0}),('slalom',{}),('slalom',{'spring':5400}),('slalom',{'damping':230}),('straight',{}),('stop',{}),('bend',{}),('loss',{})]:
    r=run(scene,settings);f=r['frames']
    assert len(f)==601 and all(math.isfinite(v) for row in f for v in row[:23])
    assert all(abs(row[25])<.30 and abs(row[26])<.30 for row in f)
    if scene=='loss':assert all(row[22]==0 for row in f[200:280])
    rows.append(dict(scene=scene,mode='proxy_centroid',**r['p'],**r['score']))
assert rows[1]['travel']>rows[0]['travel']+3
assert rows[1]['travel']!=rows[2]['travel'] and rows[1]['travel']!=rows[3]['travel']
assert rows[1]['roll']>rows[0]['roll']+1
with (ROOT/'physics-checks.csv').open('w',newline='') as dest:
    w=csv.DictWriter(dest,fieldnames=list(rows[0]))
    w.writeheader();w.writerows(rows)
print('Passed differential suspension and five fast scenarios.')


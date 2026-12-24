"""Offline sensor-only smoke test. Does not score closed-loop performance."""
import math,json,gzip,monte as m
from rough_fusion import ScanTrack,annotate
def evaluate(i):
    arc=json.load(gzip.open(f'adaptive100/{i:03}.json.gz'))
    cfg=arc['summary']['condition']
    for s in m.ORDER:
        m.b.worker_start(s,dict(m.b.DEFAULT,**m.CONTROL),True,m.SYNC)
        bus=m.b.trial.bus
        tracker=ScanTrack(bus.sync)
        lost=0
        for k,f in enumerate(arc['frames'][s]):
            rr=[math.inf]*720
            for beam,r in f[35] or []:rr[beam]=r
            q=k-round(cfg['delay']*20)
            obs=[]
            if q>=0 and q%4==0 and not(s=='loss' and 200<=q<280):
                _,boxes,centroids=arc['detections'][s][q//4]
                obs=annotate(boxes,centroids)
            bus.tick(k,rr,obs)
            lost+=bus.controller.stale_stopped
        print(i,s,round(lost*.05,2),tracker.stats['duplicate'],tracker.stats['multiple_boxes'],tracker.stats['expired'])
if __name__=='__main__':
    for i in (1,2,3,5,7,10,44,73,100):evaluate(i)


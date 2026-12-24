"""Synthetic camera for steering unit probes ONLY. Not used in MC."""
import monte as m, math, adaptive, rough_fusion, steering
def probe(j,s,test):
    c=m.plan()[j-1]
    p=dict(m.b.DEFAULT,**m.CONTROL)
    for k in ('rough','noise','pace'):p[k]=c[k]
    m.b.worker_start(s,p,True,m.SYNC)
    t=m.b.trial
    t.p=dict(t.p,delay=c['delay'])
    t.rng=m.np.random.default_rng(c['seed'])
    adaptive.install(t.bus)
    rough_fusion.attach(t)
    if test:st=steering.Steering(t.bus)
    while t.i<601:
        a=t.pose()
        x,y=a[9]-a[1],a[10]-a[2]
        ang=math.atan2(y*math.cos(a[8])-x*math.sin(a[8]),x*math.cos(a[8])+y*math.sin(a[8])-.204)
        cx=round(320-457*math.tan(ang))
        t.advance(([[cx-60,0,cx+60,470,800]],[[cx,235,cx*9//640,128,128,1000]+[0]*47]) if abs(ang)<.61 else ([],[]))
    z=m.b.evaluate(t.frames,t.p,m.GOAL)
    return round(z['coverage'],1),round(z['rmse'],3),round(max(abs(f[15]) for f in t.frames)*57.296),dict(st.stats) if test else ''
if __name__=='__main__':
    for j,s in [(75,'straight'),(98,'straight'),(2,'slalom'),(44,'slalom'),(67,'bend'),(98,'bend'),(1,'straight')]:
        print(j,s,probe(j,s,False),probe(j,s,True),flush=True)


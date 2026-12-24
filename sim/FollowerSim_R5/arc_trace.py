"""Read-only observer at the simulation planner's record boundary."""
import copy,sys,math
from planner_h import predict,margin

def rnd(x):return round(float(x),7)
def trace(plan):
    rows={}
    record=plan.record
    command=plan.command
    def start(*args,**kw):
        nonlocal held
        held=plan.release.held
        return command(*args,**kw)
    held=False
    def capture(now,mode,orig,actual,clearance):
        if mode in ('hold','bypass'):
            frame=sys._getframe(1)
            while frame and frame.f_code.co_name!='command':frame=frame.f_back
            assert frame and frame.f_locals['self'] is plan
            rows[round(10*now)]=inspect(plan,frame.f_locals,held,actual)
        return record(now,mode,orig,actual,clearance)
    plan.command=start
    plan.record=capture
    return rows

def inspect(plan,d,held,actual):
    shadow=copy.copy(d['n'])
    act=plan.decisions[-1][1]
    options=d['options']
    order=d['order']
    rank={j:i+1 for i,j in enumerate(order)}
    chosen=d['best'][0] if d['best'] is not None else -1
    scan=d['scan']
    virtual=32 if d['p'] is not None and plan.memory_only else 0
    live=scan[:-32] if virtual else scan
    params=(plan.l,plan.r,shadow.latency_s,shadow.max_decel,plan.risk)
    gap=lambda points:min((max(abs(x+.226)-.25,abs(y)-.24) for x,y in points),default=5.)
    need=margin((plan.l+plan.r)/2,(plan.r-plan.l)/.422,0,plan.risk)
    pure=predict(live,*zip(*options),*params)[1] if virtual and act=='blocked' else None
    w=d['w']
    def rule(u,b):
        if abs(u)<.015:
            if abs(b)<.03:return 'zero'
            if abs(w)<.03 or b*w<=0 or abs(b)>abs(w)+1e-6:return 'turn'
    rows=[]
    for j,(u,b) in enumerate(options):
        g,h=d['gaps'][j],d['slack'][j]
        reason='gap' if g<.083 else 'reserve'
        assert (h>=0)==(j in rank)
        rows.append([rnd(u),rnd(b),rnd(g),rnd(h),reason,rank.get(j,0),None,None,None,
                     rnd(pure[j]) if pure is not None else None,rnd(d['bearing'][j])])
    found=-1
    for j in order:
        row=rows[j]
        u,b=options[j]
        if found>=0:
            row[4]='rank'
            continue
        test=rule(u,b)
        if test:
            row[4]=test
            continue
        u=shadow.obstacle_limited(u,None,b)
        u,b=shadow.stopped_turn(u,b,None)
        extra=d['slack'][j]
        if (u,b)!=options[j]:
            row[6:8]=[rnd(u),rnd(b)]
            if rule(u,b):
                row[4]='limit'
                continue
            extra=predict(scan,[u],[b],*params)[1][0]
            row[8]=rnd(extra)
            if extra<0:
                row[4]='recheck'
                continue
        if held and extra<.010:
            row[4]='restart'
            continue
        found=j
        assert d['best'][1:3]==(u,b)
        row[4]='confirm' if act=='confirm' else 'chosen'
    assert found==chosen and ((chosen<0)==(act=='blocked'))
    assert actual==((0.,0.) if act in ('blocked','confirm') else d['best'][1:3])
    return dict(action=act,held=held,pick=chosen,opts=rows,start=rnd(gap(scan)),need=rnd(need),
        real=rnd(gap(live)),virtual=virtual,params=list(map(rnd,params)),want=[rnd(d['v']),rnd(w)],
        scan=[[round(float(x+.226),4),round(float(y),4)] for x,y in scan],
        reaction=math.ceil((shadow.latency_s+.10+.04*plan.risk)/.05))


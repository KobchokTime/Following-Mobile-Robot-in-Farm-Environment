"""Post-hoc timing diagnostics. Preserve the frozen pass/fail measure."""
import csv,io,gzip,json,statistics
from crowd import OUT,SCENES,m
def first(fs,cond):
    return next((f[0] for f in fs if cond(f)),None)
def describe(fs):
    block=first(fs,lambda f:f[40])
    lost=first(fs,lambda f:f[24]=='LOST')
    times=[f[0] for f in fs for u in f[38] if u[2]=='T']
    def after(t):
        if t is not None:return next((x for x in times if x>t),None)
    # Independent line-of-sight check against the trunk alone.
    def oak(f):
        if not f[37]:return False
        v=f.copy();v[36]=[1000,1000]
        import crowd
        return crowd.checks(v)[0]
    trunk=first(fs,oak)
    return dict(block=block,trunk=trunk,lost=lost,next_target_after_lost=after(lost),
                last_target=times[-1] if times else None,
                lost_before_tree=bool(trunk is not None and lost is not None and lost<trunk),
                before_event_missing=not any(t<=5 for t in times))
def main():
    rows=json.loads((OUT/'summary.json').read_bytes())
    data=[]
    for j,row in enumerate(rows,1):
        trial=json.loads(gzip.decompress((OUT/f'{j:03}.json.gz').read_bytes()))
        for s in SCENES:
            z=row['scores'][s]
            data.append(dict(scene=s,round=j,event=row['condition']['event'],wrong=z['first_wrong'],
                wrong_s=z['wrong_s'],**describe(trial['frames'][s])))
    for s in SCENES:
        rows_s=[r for r in data if r['scene']==s]
        print(s,len(rows_s))
        for key in ('trunk','lost','lost_before_tree','next_target_after_lost','before_event_missing'):
            print(key,sum(bool(r[key]) for r in rows_s))
        for key in ('lost','wrong','trunk','last_target'):
            dt=[round(r[key]-r['event'],3) for r in rows_s if r[key]!=None]
            if dt:print(key,'vs event',min(dt),statistics.median(dt),max(dt))
        wrong=[r['wrong_s'] for r in rows_s if r['wrong'] is not None]
        if wrong:print('wrong_s',min(wrong),statistics.median(wrong),max(wrong))
    if len(rows)==100:
        buf=io.StringIO()
        w=csv.DictWriter(buf,fieldnames=list(data[0]))
        w.writeheader();w.writerows(data)
        m.atomic(OUT/'events.csv',buf.getvalue().encode('utf-8-sig'))
if __name__=='__main__':main()

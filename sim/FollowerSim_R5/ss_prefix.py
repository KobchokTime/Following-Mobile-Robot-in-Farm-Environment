"""Check camera equality before the first motion difference in each matched pair."""
import s_study as study
from itertools import combinations
from collections import Counter
root=study.OUT
audit=study.c.h.read(root/'audit.json')
assert audit['verified']==100 and study.protocol()==study.c.h.read(root/'manifest.json')
stats={a:Counter() for a in study.ARMS}
mismatches=[]
for n in range(1,101):
    assert study.m.digest(root/f'{n:03}.json.gz')==audit['hashes'][str(n)]
    trials=study.raw(n)['records']
    trials['S']=study.full.raw(n)
    for a in study.ARMS:
        r=trials['S']['frames']['tree']
        f=trials[a]['frames']['tree']
        changes=[i for i,(x,y) in enumerate(zip(r,f)) if x[16:18]!=y[16:18]]
        stats[a]['command_changed_trials']+=int(bool(changes))
        stats[a]['total_trials']+=1
    for a,b in combinations(trials,2):
        x,y=trials[a],trials[b]
        for j in range(151):
            if x['frames']['tree'][j*4][1:9]!=y['frames']['tree'][j*4][1:9]:break
            da=x['detections']['tree'][j]
            db=y['detections']['tree'][j]
            if da[0]!=db[0]:mismatches.append([n,a,b,j,da[1:3]!=db[1:3]])
report=dict(stats=stats,pre_motion_differences=mismatches)
study.m.atomic(root/'prefix.json',study.m.encode(report))
print(stats,len(mismatches),mismatches[:10])


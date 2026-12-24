"""Measure where paired R-I/S runs lose following distance without changing scoring."""
import json, statistics, collections
import s_run as lab
import numpy as np

def in_band(f):
    return .899999999 <= f[13] <= 1.500000001

def measure(rec):
    fs=rec['frames']['tree']
    z=rec['summary']['scores']['tree']
    finish=fs[0][37][0]+.55
    first=next((i for i,f in enumerate(fs) if f[1]>finish),len(fs))
    assert z['past']==(fs[-1][1]>finish)
    far=[f for f in fs if f[13]>1.500000001]
    close=sum(f[13]<.899999999 for f in fs)
    assert abs(z['coverage']-100*(601-close-len(far))/601)<1e-7
    # 20 consecutive samples in band at 20 Hz, with the correct ID.
    delay=next(((i-first)/20 for i in range(first,len(fs)-20)
                if all(in_band(f) and f[39]=='T' for f in fs[i:i+20])),None)
    return dict(past=z['past'],near=close,far=len(far),states=dict(collections.Counter(f[24] for f in far)),
                id_ok_far=sum(f[39]=='T' for f in far),after=sum(f[13]>1.500000001 for f in fs[first:]),
                delay_s=delay,cross_s=first/20 if first<len(fs) else None,
                gap_at_cross=fs[first][13] if first<len(fs) else None)

if __name__=='__main__':
    rows=[]
    for i in range(1,101):
        old,new=lab.reference('I',i),lab.raw(i)
        assert old['summary']['condition']==new['summary']['condition']
        rows.append(dict(round=i,seed=new['summary']['condition']['seed'],I=measure(old),S=measure(new)))
    common=[r for r in rows if r['S']['past'] and r['I']['past']]
    matched=[r for r in common if all(r[k]['delay_s']!=None for k in 'IS')]
    out=dict(both_cross=len(common),both_recover=len(matched))
    for k in 'IS':
        counts=collections.Counter()
        for x in rows:counts.update(x[k]['states'])
        out[k]=dict(far_states=counts,**{key:sum(x[k][key] for x in rows) for key in ('near','far','id_ok_far')},
                    common_far=sum(x[k]['far'] for x in common),
                    common_after=sum(x[k]['after'] for x in common),
                    common_gap_median=statistics.median(x[k]['gap_at_cross'] for x in common),
                    common_regain=sum(r[k]['delay_s']!=None for r in common),
                    matched_regain_median=statistics.median(r[k]['delay_s'] for r in matched))
    summary=json.loads((lab.OUT/'summary.json').read_bytes())
    assert len(summary)==len({x['seed'] for x in rows})==100
    draws=np.random.default_rng(90411).integers(0,len(rows),size=(10000,len(rows)))
    def paired(key):
        diff=np.array([float(z['scores']['tree'][key])-float(z['base']['I']['tree'][key]) for z in summary])
        return dict(delta=float(diff.mean()),ci95=np.percentile(diff[draws].mean(axis=1),[2.5,97.5]).tolist(),
                    lower=int((diff<0).sum()),higher=int((diff>0).sum()))
    out['S_minus_RI']={k:paired(k) for k in ('passed','past','stalled','rmse','coverage','correct_pct','lost_s')}
    print(json.dumps(out))
    lab.m.atomic(lab.OUT/'distance.json',lab.m.encode(dict(out,rows=rows)))


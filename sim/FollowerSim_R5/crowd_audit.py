"""Re-score compressed archives without invoking a detector, controller or browser."""
import base64,csv,gzip,json,math,statistics,sys
from collections import Counter
import crowd as c
m=c.m
root=c.OUT
def check(i,row):
    path=root/f'{i:03}.json.gz'
    record=json.loads(gzip.decompress(path.read_bytes()))
    assert record['summary']==row and c.plan()[i-1]==row['condition']
    frames={}
    for s in c.SCENES:
        fs=record['frames'][s]
        dets=record['detections'][s]
        z=row['scores'][s]
        assert len(fs)==601 and len(dets)==151
        assert all(len(bytes.fromhex(d[0]))==32 and d[1]==f[34] and len(d[1])==len(d[2]) for f,d in zip(fs[::4],dets))
        path0,guests,oak=c.trajectory(s,row['condition'])
        count=Counter();prev=None;idsw=back=pub=0;first=None;last=-100;value='-';firstperson=None
        for j,f in enumerate(fs):
            assert len(f)==42 and f[0]==j/20 and f[36]==guests[j][:2] and f[37]==oak
            assert all(abs(a-b)<.000001 for a,b in zip(f[9:13],path0[j]))
            assert (f[35] is not None)==(j%2==0) and bool(f[38])==bool(f[32])
            assert tuple(f[40:])==c.checks(f)
            for cx,r,k in f[38]:
                pub+=1
                assert k==c.label(f,cx,r)
                last=j;value=k
                if k in ('T','D'):
                    if firstperson is None:firstperson=k
                    if k=='D' and first is None:first=f[0]
                    if prev and prev!=k:
                        idsw+=k=='D';back+=k=='T'
                    prev=k
            assert f[39]==(value if j-last<=7 else '-')
            if j<600:count[f[39]]+=1
        assert pub==z['fused'] and idsw==z['switches'] and back==z['returns']
        assert z['wrong']==(first is not None) and z['wrong_first']==(firstperson=='D')
        assert z['first_wrong']==first and z['correct_pct']==count['T']/6
        for tag,key in [('D','wrong_s'),('O','object_s'),('?','unknown_s'),('-','absent_s')]:
            assert z[key]==count[tag]/20
        assert z['lost_s']==sum(f[24]=='LOST' for f in fs[:-1])/20
        assert z['blocked_s']==sum(f[40] for f in fs[:-1])/20
        assert z['overlap']==any(f[41] for f in fs) and z['final']==fs[-1][39]
        rmse=math.sqrt(statistics.mean((f[13]-1.2)**2 for f in fs))
        band=sum(.899999999<=f[13]<=1.500000001 for f in fs)/601
        assert abs(rmse-z['rmse'])<1e-9 and abs(100*band-z['coverage'])<1e-9
        follow=bool(pub and band>=.85 and rmse<=.26 and not any(f[24]=='CONTACT' for f in fs))
        assert follow==z['follow']
        assert z['passed']==(follow and first is None and count['T']>=510 and fs[-1][39]=='T' and not z['overlap'])
        c.h.validate_calls(z)
        assert 'trim' not in z['steering']
        frames[s]=[c.mini(f) for f in fs]
    return frames,m.digest(path)

def stats(hist):
    out={}
    for s in c.SCENES+['all']:
        a=[z for row in hist for k,z in row['scores'].items() if s=='all' or s==k]
        if not a:continue
        count=lambda pred:sum(pred(z) for z in a)
        out[s]=dict(n=len(a),**{k:round(sum(z[k] for z in a),3) for k in
            'passed follow switches returns wrong wrong_first wrong_s unknown_s object_s absent_s lost_s overlap contact'.split()},
            correct_pct=round(statistics.mean(z['correct_pct'] for z in a),3),
            lost_trials=count(lambda z:z['lost_s']>0),blocked=count(lambda z:z['blocked_s']>0),
            end_target=count(lambda z:z['final']=='T'),no_lock=count(lambda z:not z['fused']),
            any_multi_box=count(lambda z:z['multi_images']>0),any_object=count(lambda z:z['object_s']>0),
            median_rmse=round(statistics.median(z['rmse'] for z in a),4),
            reasons=Counter(x for z in a for x in z['reasons']))
    return out
def main():
    rows=json.loads((root/'summary.json').read_bytes())
    st=stats(rows)
    print(json.dumps(st,indent=1))
    if '--stats' in sys.argv:return
    assert c.protocol()==json.loads((root/'manifest.json').read_bytes())
    visual=[];hashes={}
    for i,row in enumerate(rows,1):
        frames,hashes[i]=check(i,row)
        visual.append(frames)
    print('Verified rounds',len(visual),flush=True)
    if len(rows)!=100:return
    with (root/'results.csv').open(encoding='utf-8-sig',newline='') as f:
        table=list(csv.DictReader(f))
    assert len(table)==300
    for d,(row,s) in zip(table,[(r,s) for r in rows for s in c.SCENES]):
        z=row['scores'][s]
        assert d['scene']==s and d['seed']==str(row['condition']['seed'])
        assert all(d[key]==('' if z[key] is None else str(z[key])) for key in c.FIELDS)
    res=dict(rounds=100,trials=300,cameras=45300,summary=st,hashes=hashes,
        files={f:m.digest(root/f) for f in ('manifest.json','results.csv','summary.json')})
    m.atomic(root/'audit.json',m.encode(res))
    payload=m.encode(dict(history=rows,frames=visual,csv=base64.b64encode((root/'results.csv').read_bytes()).decode())).decode()
    html=(c.HERE/'crowd.html').read_text(encoding='utf-8')
    js=(c.HERE/'crowd.js').read_text(encoding='utf-8')
    html=html.replace('<script type="module" src="./crowd.js"></script>','<script>window.RECORD='+payload+'</script><script type="module">'+js+'</script>')
    m.atomic(root/'review.html',html.encode())
    print('Review written')
if __name__=='__main__':main()

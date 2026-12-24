"""Evidence checks and one-page replay export for the local diagnostic."""
from arc_run import ROOTS,OUT,r,m,HERE,c,clearance
import json,gzip,csv,base64,sys,collections,itertools,statistics,math
from pathlib import Path
def evidence():
    archive=c.h.read(r.OUT/'audit.json')
    from unittest.mock import patch
    with patch.object(m,'ORDER',list(m.b.SCENES)):config=r.protocol()
    assert config==c.h.read(r.OUT/'manifest.json')
    for n,h in archive['files'].items():assert m.digest(r.OUT/n)==h
    for a,root in ROOTS.items():
        records=[]
        for i in range(1,101):
            if a=='O':assert m.digest(root/f'{i:03}.json.gz')==archive['hashes'][str(i)]
            data=r.raw(root,i)
            assert data['summary']['condition']==config['plan'][i-1]
            scores=data['summary']['scores']
            assert all(not scores[s]['plan_counts'].get('predictions',0) for s in ('cross','twin'))
            score=scores['tree']
            acts={t:act for t,act,g in score['l_decisions']}
            frames=data['frames']['tree']
            steady=[]
            for j,f in enumerate(frames[:-1]):
                steady.append(f[13]>1.5 and f[24]=='HOLD' and clearance(f)<=.30 and acts.get(j//2/10)=='blocked')
            spans=[];j=0
            for bad,seq in itertools.groupby(steady):
                n=len(list(seq))
                if bad and n>=20:spans.append([j,j+n])
                j+=n
            e=archive['tree_events'][i-1][a]
            assert e['stalled']==bool(spans) and sum(steady)/20==e['near_hold']
            if spans:assert max(v-u for u,v in spans)/20==e['peak_s']
            d=dict(num=i,passed=score['passed'],past=e['past'],peak=e['peak_s'],hold=e['near_hold'],spans=spans,
                   correct=sum(frames[j][39]=='T' for u,v in spans for j in range(u,v)),
                   wrong=sum(frames[j][39]=='D' for u,v in spans for j in range(u,v)),
                   all_frames=sum(v-u for u,v in spans),contact=score['overlap'],
                   min_gap=e['min_trunk_m'],count=score['plan_counts'].get('predictions',0),
                   gate=score['l_decisions'],commands=[[f[k] for k in (0,13,24,39,14,16,17)] for f in frames[::2]])
            records.append(d)
        m.atomic(OUT/(a+'.reference.gz'),gzip.compress(m.encode(records)))
        print(a,sum(bool(z['spans']) for z in records),sum(z['correct'] for z in records),sum(z['all_frames'] for z in records),flush=True)

def analyze():
    ref={a:json.loads(gzip.decompress((OUT/(a+'.reference.gz')).read_bytes())) for a in ROOTS}
    values={a:collections.Counter() for a in ROOTS}
    ids=[];audit={};groups={};all_rows=[]
    paths=sorted(OUT.glob('[0-9][0-9][0-9].json.gz'))
    for path in paths:
        i=int(path.name[:3])
        doc=json.loads(gzip.decompress(path.read_bytes()))
        summary=doc['summary']
        assert summary['num']==i and summary['seed']==c.plan()[i-1]['seed']
        series=doc['series']
        audit[i]=m.digest(path)
        ids.append(i)
        for a,rows in series.items():
            record=ref[a][i-1]
            d=values[a]
            assert len(rows)==301
            assert [[q['t'],q['gap'],q['state'],q['id'],q['speed'],*q['cmd']] for q in rows]==record['commands']
            assert [[q['t'],q['action']] for q in rows if q.get('opts')]==[v[:2] for v in record['gate']]
            assert sum(len(q.get('opts',[])) for q in rows)==summary['count'][a]==record['count']
            d['verified']+=1
            if summary.get('matched'):d['identical_images']+=summary['matched'][a]
            d['verified_stalls']+=bool(record['spans'])
            d['choices']+=record['count']
            first=True
            for j,q in enumerate(rows):
                opts=q.get('opts',[])
                if not opts:continue
                codes=collections.Counter(o[4] for o in opts)
                assert codes['chosen']==int(q['action'] in ('go','release'))
                assert codes['confirm']==int(q['action']=='confirm')
                assert all((o[5]==0)==(o[4] in ('gap','reserve')) for o in opts)
                if q['pick']>=0:assert opts[q['pick']][4] in ('chosen','confirm')
                elif q['action']=='blocked':assert not codes['rank'] and q['cmd']==[0,0]
                d['ticks']+=1
                if q['action']!='blocked':continue
                d['blocked']+=1
                d['all_geometry']+=int(max(o[3] for o in opts)<0)
                d['restart_ticks']+=bool(codes['restart'])
                if not any(2*j<v and 2*j+2>u for u,v in record['spans']):continue
                instant=q['start']<q['need']
                real=q['real']<q['need']
                base=q['start']<.083
                sweep=max(o[3] for o in opts)<0
                if instant:
                    assert sweep
                    if real:
                        sx,sy=min(q['scan'][:len(q['scan'])-q['virtual']],key=lambda p:max(abs(p[0])-.25,abs(p[1])-.24))
                        x,y,h=q['pose'];tx,ty,rad=q['tree']
                        world=complex(x,y)+complex(sx,sy)*complex(math.cos(h),math.sin(h))
                        delta=abs(abs(world-complex(tx,ty))-rad)
                        d['near_trunk_10cm']+=int(delta<=.10)
                mem=bool(q['virtual'])
                rescue=mem and sweep and any(o[9]>=0 for o in opts)
                for key,val in dict(stuck=1,initial=instant,live_initial=real,under_base=base,
                    motion=sweep and not instant,geometry=sweep,release_only=not sweep and bool(codes['restart']),
                    remembered=mem,mem_rescue=rescue,tracking=q['id']=='T',stopped=q['speed']<.05,
                    zero_forward=all(o[0]>=0 for o in opts)).items():
                    d[key]+=int(val)
                    if first:d['entry_'+key]+=int(val)
                first=False
                for k,v in codes.items():d['reject_'+k]+=v
            all_rows.append([i,a,summary['seed'],record['count'],record['peak'],record['hold'],record['correct']/20,record['all_frames']/20,record['passed'],record['past']])
    for a,records in ref.items():
        stalled=[q for q in records if q['spans']]
        groups[a]=dict(stalled=len(stalled),peak_median=statistics.median(q['peak'] for q in stalled),
             held=sum(q['all_frames'] for q in stalled)/20,correct=sum(q['correct'] for q in stalled)/20,
             wrong=sum(q['wrong'] for q in stalled)/20,contact=sum(q['contact'] for q in stalled),
             below=sum(q['min_gap']<.083 for q in stalled),passed=sum(q['passed'] for q in records),
             past=sum(q['past'] for q in records),count=sum(q['count'] for q in records))
        print(a,groups[a],dict(values[a]))
    with (OUT/'stalls.csv').open('w',encoding='utf-8-sig',newline='') as file:
        w=csv.writer(file);w.writerow(['round','arm','seed','candidates','peak_s','near_hold_s','stable_T_s','stalled_s','pass','past_tree'])
        w.writerows(all_rows)
    payload=dict(reference=groups,verified=values,seeds=ids,missing=sorted(set(range(1,101))-set(ids)),hashes=audit)
    m.atomic(OUT/'audit.json',m.encode(payload))
    return payload
def pack():
    summary=[];data={}
    for i in c.h.read(OUT/'audit.json')['seeds']:
        blob=(OUT/f'{i:03}.json.gz').read_bytes()
        summary.append(json.loads(gzip.decompress(blob))['summary'])
        data[i]=base64.b64encode(blob).decode()
    html=(HERE/'arc.html').read_text(encoding='utf-8').split('<script src="arc_view.js">')[0]
    html+='<script>window.PACK='+json.dumps(dict(list=summary,data=data),separators=(',',':'))+'</script>'
    for js in ('arc_view.js','arc.js'):html+='<script>'+(HERE/js).read_text(encoding='utf-8')+'</script>'
    m.atomic(OUT/'review.html',(html+'</html>').encode())
    m.atomic(OUT/'verified.json',m.encode(summary))
if __name__=='__main__':
    if '--verify' in sys.argv:evidence()
    analyze()
    if '--pack' in sys.argv:pack()


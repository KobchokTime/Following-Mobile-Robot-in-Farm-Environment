"""Isolated, resumable R5 A/B run against archived adaptive100 evidence."""
import csv, gzip, io, json, sys, webbrowser
import monte as m
from adaptive import install
from rough_track import ScanTrack

HERE = m.b.HERE
OLD = HERE/'adaptive100'
m.BASE = HERE/'tracking100'
m.PORT = 8900
m.URL = 'http://127.0.0.1:8900'
original_init, original_manifest, original_advance = m.initialize, m.manifest, m.advance
baseline = json.loads((OLD/'summary.json').read_bytes())

def initialize(scene, cond):
    global observer, tracker
    pose = original_init(scene, cond)
    observer = install(m.b.trial.bus)
    tracker=ScanTrack(m.b.trial.bus.sync)
    return pose

def advance(idx, jpg):
    result = original_advance(idx, jpg)
    if 'stats' in result:
        result['stats']['adaptive_calls'] = observer.calls
        result['stats']['tracking']=dict(tracker.stats)
        result['stats']['lost_s']=round(.05*sum(f[24]=='LOST' for f in result['frames'][:-1]),3)
    return result

def manifest():
    cfg = original_manifest()
    prev=json.loads((OLD/'manifest.json').read_bytes())
    if m.digest(OLD/'manifest.json')!='7389707988df460ea598ec43c71f647aa4789aa063fa314122d81fa9a7acd1a2':
        raise ValueError('Unexpected Adaptive FF configuration')
    if cfg != {k:v for k,v in prev.items() if k!='variant'} or [x['condition'] for x in baseline]!=cfg['plan']:
        raise ValueError('Plan mismatch')
    for name,sha in prev['variant']['files'].items():
        if m.digest(HERE/name)!=sha:raise ValueError('Changed file '+name)
    return dict(prev, tracking=dict(name='Rough terrain tracking and re-acquisition',
        replaces='Post-lock SyncFusion camera association and LiDAR tracking at 10 Hz',
        files={n:m.digest(HERE/n) for n in ('rough_track.py','tracking.py','tracking.js')},
        reference={n:m.digest(OLD/n) for n in ('manifest.json','summary.json','results.csv','audit.json','verified.csv')}))

m.initialize, m.manifest, m.advance = initialize, manifest, advance

with (OLD/'verified.csv').open(encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        baseline[int(r['round'])-1]['scores'][r['scene']]['lost_s']=round(float(r['lost_s']),3)

def paired(history):
    stream=io.StringIO()
    w=csv.writer(stream)
    fields=['passed','rmse','coverage','lost_s','contact','hits','minimum','reasons']
    w.writerow([*baseline[0]['condition'],'scene',*[p+k for k in fields for p in ('adaptive_','tracking_')],'adaptive_calls','camera_back','reacquired'])
    for r,old in zip(history,baseline):
        assert old['condition']==r['condition']
        for s in m.ORDER:
            a,b=old['scores'][s],r['scores'][s]
            w.writerow([*r['condition'].values(),s,*['+'.join(row[k]) if k=='reasons' else row[k]
                        for k in fields for row in (a,b)],b['adaptive_calls'],b['tracking'].get('camera_back',0),b['tracking'].get('reacquired',0)])
    return stream.getvalue().encode('utf-8-sig')

def frames(folder, i):
    with gzip.open(folder/f'{i:03}.json.gz') as f:
        return json.load(f)['frames']

class API(m.API):
    def do_GET(self):
        if self.headers.get('Host')!=m.URL[7:]:return self.send_error(403)
        name=m.urlsplit(self.path).path[1:] or 'tracking.html'
        if name in ('tracking.html','tracking.js'):
            return self.reply((HERE/name).read_bytes(),'text/javascript' if name.endswith('js') else 'text/html; charset=utf-8')
        if name=='baseline':return self.reply(baseline)
        if name=='paired.csv':return self.reply(paired(m.run.history.copy()),'text/csv')
        if name.startswith('old/') and name[4:].isdigit() and 1<=int(name[4:])<=100:
            return self.reply({s:[[x[13],int(x[24]=='LOST')] for x in rows] for s,rows in frames(OLD,int(name[4:])).items()})
        if name=='final' and len(m.run.history)==100:
            return self.reply({s:[[x[k] for k in (0,13,14,22,24,32,33)] for x in rows]
                                for s,rows in frames(m.BASE,100).items()})
        if name in ('mc.html','mc.js'):return self.send_error(404)
        return super().do_GET()

if __name__=='__main__':
    try:server=m.ThreadingHTTPServer(('127.0.0.1',m.PORT),API)
    except OSError:
        if '--open' not in sys.argv:raise
        from urllib.request import urlopen
        assert json.load(urlopen(m.URL+'/manifest.json',timeout=5))==manifest()
        webbrowser.open(m.URL)
    else:
        m.run=m.Run()
        print(m.URL,'completed:',len(m.run.history),flush=True)
        if '--open' in sys.argv:webbrowser.open(m.URL)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:
            server.server_close()
            for pool in m.run.pools.values():pool.shutdown()




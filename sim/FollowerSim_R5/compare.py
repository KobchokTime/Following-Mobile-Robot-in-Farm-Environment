"""Isolated, resumable R5 A/B run against archived mc100 evidence."""
import csv, gzip, io, json, sys, webbrowser
import monte as m
from adaptive import install

HERE = m.b.HERE
OLD = HERE/'mc100'
m.BASE = HERE/'adaptive100'
m.PORT = 8899
m.URL = 'http://127.0.0.1:8899'
original_init, original_manifest, original_advance = m.initialize, m.manifest, m.advance
baseline = json.loads((OLD/'summary.json').read_bytes())

def initialize(scene, cond):
    global observer
    pose = original_init(scene, cond)
    observer = install(m.b.trial.bus)
    return pose

def advance(idx, jpg):
    result = original_advance(idx, jpg)
    if 'stats' in result:
        result['stats']['adaptive_calls'] = observer.calls
    return result

def manifest():
    cfg = original_manifest()
    if cfg != json.loads((OLD/'manifest.json').read_bytes()) or [x['condition'] for x in baseline] != cfg['plan']:
        raise ValueError('Baseline mismatch')
    return dict(cfg, variant=dict(name='Adaptive Feedforward', projection_limit_m=.22,
                tau_s=[.35,.16], replaces='speed_command, legacy integral ff gain and decay unused',
                files={n:m.digest(HERE/n) for n in ('adaptive.py','compare.py','monte.py','bench.py','compare.js')},
                reference={n:m.digest(OLD/n) for n in ('manifest.json','summary.json','results.csv','audit.json')}))

m.initialize, m.manifest, m.advance = initialize, manifest, advance

def paired(history):
    stream=io.StringIO()
    w=csv.writer(stream)
    fields=['passed','rmse','coverage','lost','contact','hits','minimum','reasons']
    w.writerow([*baseline[0]['condition'],'scene',*[p+k for k in fields for p in ('old_','adaptive_')],'adaptive_calls'])
    for r,old in zip(history,baseline):
        assert old['condition']==r['condition']
        for s in m.ORDER:
            a,b=old['scores'][s],r['scores'][s]
            w.writerow([*r['condition'].values(),s,*['+'.join(row[k]) if k=='reasons' else row[k]
                        for k in fields for row in (a,b)],b['adaptive_calls']])
    return stream.getvalue().encode('utf-8-sig')

def frames(folder, i):
    with gzip.open(folder/f'{i:03}.json.gz') as f:
        return json.load(f)['frames']

class API(m.API):
    def do_GET(self):
        if self.headers.get('Host')!=m.URL[7:]:return self.send_error(403)
        name=m.urlsplit(self.path).path[1:] or 'compare.html'
        if name in ('compare.html','compare.js'):
            return self.reply((HERE/name).read_bytes(),'text/javascript' if name.endswith('js') else 'text/html; charset=utf-8')
        if name=='baseline':return self.reply(baseline)
        if name=='paired.csv':return self.reply(paired(m.run.history.copy()),'text/csv')
        if name.startswith('old/') and name[4:].isdigit() and 1<=int(name[4:])<=100:
            return self.reply({s:[x[13] for x in rows] for s,rows in frames(OLD,int(name[4:])).items()})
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


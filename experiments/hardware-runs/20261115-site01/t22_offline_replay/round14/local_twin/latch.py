import json, re, sys
from pathlib import Path
import collections
S = Path(sys.argv[1])
rows = json.load(open(S/'r14/local_rows_r14.json'))
pat = re.compile(r'\[(\d+\.\d+)\].*\[CONFLICT\] (far-box waiting|on reason=\S+) .*?box_bearing=(-?[\d.]+)deg box_range=([\d.a-z]+)')
def states(d): return [json.loads(l) for l in open(d/'state.jsonl')]
for r in rows:
    if r['code'] != 'r14' or not r['far_box']: continue
    n = f"{r['scenario']}_s{r['seed']}_a{r['attempt']}"
    a, b = S/f'r13/local_runs/{n}_r13', S/f'r14/local_runs/{n}_r14'
    sa, sb = states(a), states(b)
    EPOCH = json.load(open(b/'run.json'))['log_offset_s']
    ev = [(float(m[1])-EPOCH, m[2], m[3], m[4]) for l in open(b/'sync_fusion.log', encoding='utf-8') if (m := pat.search(l))]
    t0 = next(e[0] for e in ev if e[1].startswith('far'))
    near = min(sa, key=lambda s: abs(s['t']-t0)); tg = near['people']['target']
    pub = [s['t'] for s in sa if s['synced'] and s['t'] <= t0+0.05]
    div = next((x['t'] for x, y in zip(sa, sb) if x['robot'] != y['robot']), None)
    bys = [(k, round(p['range_m'],2), round(p['bearing_deg'])) for k, p in near['people'].items() if k != 'target']
    print(n, f"t={t0:.2f} target {tg['bearing_deg']:.0f}deg {tg['range_m']:.2f}m last_pub {t0-pub[-1] if pub else -1:.2f}s before w={near['robot']['w']:.2f} diverge={div}", bys, [(round(e[0],2),)+e[1:] for e in ev])

    post = collections.Counter(str(x) for q in sb if q['t'] > t0 for x in (q['synced'] or ['-']))
    pa = collections.Counter(str(x) for q in sa if q['t'] > t0 for x in (q['synced'] or ['-']))
    cont = [l.split(']: ')[1].strip()[:150] for l in open(a/'sync_fusion.log', encoding='utf-8') if '[LIDAR] out-of-view stop' in l and float(re.search(r'\[(\d+\.\d+)\]', l)[1])-EPOCH < t0]
    print('    after: r13', dict(pa), 'r14', dict(post), '| stops before:', len(cont), cont[-1:] )

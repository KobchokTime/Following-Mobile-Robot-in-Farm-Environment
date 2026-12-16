"""Publications long after the target was last followed: how often, and what the robot did."""
import json, sys, math, collections
from pathlib import Path
S = Path(sys.argv[1]); AGE = 3.5
for code, root in (('r13', S/'r13/local_runs'), ('r14', S/'r14/local_runs')):
    runs = ev = 0; per = collections.Counter(); moved = []; who = collections.Counter(); fwd = 0
    for d in sorted(root.glob(f'*_{code}')):
        st = [json.loads(l) for l in open(d/'state.jsonl')]
        last = None; hit = []
        for s in st:
            if 'target' in s['synced']: last = s['t']
            elif s['synced'] and last is not None and s['t'] - last > AGE: hit.append({**s, 'age': s['t'] - last}); who.update(map(str, s['synced']))
        if not hit: continue
        runs += 1; ev += len(hit); per[d.name.rsplit('_s', 1)[0]] += 1
        back = next((s['t'] for s in st if s['t'] > hit[0]['t'] and 'target' in s['synced']), None)  # until re-acquired
        a = [s for s in st if hit[0]['t'] - 0.05 <= s['t'] and (back is None or s['t'] < back)]; r0 = a[0]['robot']
        mv = max(math.hypot(x['robot']['x']-r0['x'], x['robot']['y']-r0['y']) for x in a); tn = max(abs(x['robot']['yaw_deg']-r0['yaw_deg']) for x in a)
        near = min(p['range_m'] for x in a for p in x['people'].values()); moved.append((round(mv, 2), round(tn), round(near, 2), d.name, round(hit[0]['age'], 1), round(hit[-1]['age'], 1), 'back' if back else 'never'))
    print(code, 'runs', runs, 'events', ev, dict(per), dict(who)); print('  max move', sorted(moved, reverse=True)[:6]); print('  max turn', sorted(moved, key=lambda m: -m[1])[:6])

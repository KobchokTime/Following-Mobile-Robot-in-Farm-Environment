"""Ticks where the command turns away from the target: |cmd.angular_z| >= 0.2 and opposite to the target's true
bearing, target at least 10 deg off centre, for at least MIN s without a break. Counted over whole runs."""
import json, sys, collections
from pathlib import Path
DEG, W, MIN = 10.0, 0.2, 0.3
def spells(path):
    out, cur = [], []
    for l in open(path):
        s = json.loads(l); b = s['people']['target']['bearing_deg']; w = s['cmd']['angular_z']
        if abs(b) >= DEG and abs(w) >= W and b * w < 0: cur.append((s['t'], b, w, s['robot']['yaw_deg'], s['robot']['v']))
        else:
            if cur and cur[-1][0] - cur[0][0] + 0.1 >= MIN - 1e-6: out.append(cur)
            cur = []
    if cur and cur[-1][0] - cur[0][0] + 0.1 >= MIN - 1e-6: out.append(cur)
    return out
if __name__ == '__main__':
    for label, root, pat in [a.split('|') for a in sys.argv[1:]]:
        files = sorted(Path(root).glob(pat)); runs = collections.Counter(); tot = 0; worst = []
        for f in files:
            sp = spells(f)
            if not sp: continue
            name = next(p for p in (f.parent.name, f.parent.parent.name) if '_s' in p and not p.endswith('_mps'))
            runs[name.rsplit('_s', 1)[0]] += 1
            d = sum(x[-1][0] - x[0][0] + 0.1 for x in sp); tot += d
            worst.append((round(max(x[-1][0] - x[0][0] + 0.1 for x in sp), 1), round(max(abs(i[1]) for x in sp for i in x)), name, round(sp[0][0][0], 1)))
        print(f'{label}: {sum(runs.values())}/{len(files)} runs, {tot:.1f} s', dict(runs)); print('   longest', sorted(worst, reverse=True)[:8])

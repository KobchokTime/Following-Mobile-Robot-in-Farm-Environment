"""Local ROS-free twin (Twin Studio runner, 3105b2b): r14 on every scenario/seed/attempt, paired with the r13 rows of
round13/local_twin/local_rows_r13.json; r13 blind_corner re-run as a control. Screening only, not the CI twin."""
import json, subprocess, sys, hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
studio, out, py = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
base = {(r['scenario'], r['seed'], r['attempt']): r for r in json.load(open(sys.argv[4])) if r['code'] == 'r13'}
def go(job):
    code, (sc, s, a) = job
    d = out / f'{sc}_s{s}_a{a}_{code}'
    p = subprocess.run([py, str(studio / 'runner/local_twin.py'), 'run', '--code', code, '--scenario', sc, '--seed', str(s), '--attempt', str(a), '--out', str(d)], capture_output=True, text=True)
    if p.returncode: raise RuntimeError(p.stderr[-800:])
    r = json.loads(p.stdout.strip().splitlines()[-1])['result']
    (d / 'sensors.json').unlink()
    log = (d / 'sync_fusion.log').read_text(encoding='utf-8')
    return dict(code=code, scenario=sc, seed=s, attempt=a, pass_=r['passed'], contact=r['contact'], final_gap_m=r['final_gap_m'],
                target_visible_share=r['target_visible_share'], extended='[LIDAR] extended follow' in log, stopped='[LIDAR] out-of-view stop' in log, far_box=log.count('[CONFLICT] far-box waiting'), latched=log.count('[CONFLICT] on'),
                state_md5=hashlib.md5((d / 'state.jsonl').read_bytes()).hexdigest())
jobs = [('r13', k) for k in sorted(base) if k[0] == 'blind_corner'] + [('r14', k) for k in sorted(base)]
go(jobs[0]); go(jobs[-1])  # export both versions once
with ThreadPoolExecutor(6) as ex: rows = list(ex.map(go, jobs))
json.dump(rows, open(out.parent / 'local_rows_r14.json', 'w'), indent=1)
ctl = [r for r in rows if r['code'] == 'r13']
key = lambda r: (r['scenario'], r['seed'], r['attempt'])
print('r13 control equal', sum(all(r[k] == base[key(r)][k] for k in ('pass_', 'final_gap_m', 'target_visible_share')) for r in ctl), 'of', len(ctl))
new = [r for r in rows if r['code'] == 'r14']
print('r14 passed', sum(r['pass_'] for r in new), 'r13 passed', sum(r['pass_'] for r in base.values()), 'of', len(new), 'contacts', sum(r['contact'] for r in new), sum(r['contact'] for r in base.values()))
print('extended in', sum(r['extended'] for r in new), 'far-box waited in', sum(r['far_box'] > 0 for r in new), 'latched in', sum(r['latched'] > 0 for r in new))
for r in new:
    b = base[key(r)]
    same = all(r[k] == b[k] for k in ('final_gap_m', 'target_visible_share'))
    if r['far_box'] or not same or r['pass_'] != b['pass_']:
        print(*key(r), f"far {r['far_box']} latch {r['latched']}", 'r13', b['pass_'], round(b['target_visible_share'], 3), round(b['final_gap_m'], 2), '-> r14', r['pass_'], round(r['target_visible_share'], 3), round(r['final_gap_m'], 2))

"""420-timing E6 sweep with probe_cov instrumentation. Usage: sweep_cov.py NAME [harness args]"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
S = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(S, '..', 'venv2', 'Scripts', 'python.exe')
BAG = 'C:/Users/Time/Documents/robot_day_data/20261115-site01/20261115T060903Z_e6_session'
CODE = os.path.join(S, '..', os.environ.get('CODE_DIR','code_fa63212'), 'ros2_yolo_ws', 'scripts')
name, extra = sys.argv[1], sys.argv[2:]
out = os.path.join(S, 'runs_' + name); os.makedirs(out, exist_ok=True)
def run(dp):
    d, p = dp
    f = os.path.join(out, f'd{d}_p{p}')
    env = dict(os.environ, PROBE=os.path.join(S, 'probe_cov.py'), PROBE_OUT=f + '_probe.json')
    subprocess.run([PY, '-I', os.path.join(S, 'replay_probe.py'), BAG, '--code', CODE, '--preset', 'e6',
                    '--yolo-delay-ms', str(d), '--timer-phase-ms', str(p), '--out', f + '.json'] + extra,
                   env=env, check=True, capture_output=True)
    res = json.load(open(f + '.json'))
    rec = json.load(open(f + '_probe.json'))
    cov = [r for r in rec if r['covered'] and not r['assisted']]
    first = next((r for r in cov if not r['covered_before']), None)
    return dict(d=d, p=p, wrong=len(res['replayed']['wrong_direction']),
                cov_pubs=len(cov), cov_dev20=sum(1 for r in cov if r.get('dev', 0) > 20),
                cov_maxdev=max((r.get('dev', 0) for r in cov), default=0),
                first=first, self_cover=bool(first and first['cover'] is not None and first['lt'] is not None
                                              and first['cover'] >= first['lt'] - 0.2),
                asst_dev20=sum(1 for r in rec if r['assisted'] and r.get('dev', 0) > 20),
                plain_dev20=sum(1 for r in rec if not r['assisted'] and not r['covered'] and r.get('dev', 0) > 20))
D = range(0, 101, 5); P = range(0, 100, 5)
with ThreadPoolExecutor(8) as ex:
    rows = list(ex.map(run, [(d, p) for d in D for p in P]))
json.dump(rows, open(os.path.join(S, f'cov_{name}.json'), 'w'), indent=0)
print(name, 'runs', len(rows), 'wrong', sum(r['wrong'] > 0 for r in rows),
      'runs_with_covered_pub', sum(r['cov_pubs'] > 0 for r in rows),
      'runs_cov_dev>20', sum(r['cov_dev20'] > 0 for r in rows),
      'self_cover_triggers', sum(r['self_cover'] for r in rows),
      'runs_assist_dev>20', sum(r['asst_dev20'] > 0 for r in rows),
      'runs_plain_dev>20', sum(r['plain_dev20'] > 0 for r in rows))

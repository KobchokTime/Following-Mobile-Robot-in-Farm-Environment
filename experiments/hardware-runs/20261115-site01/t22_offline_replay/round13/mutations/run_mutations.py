"""Round 13 mutations. Usage: run_mutations.py REPO WORKDIR PY. Each mutant must fail >= 1 test of test_walk_up."""
import re, shutil, subprocess, sys
from pathlib import Path
R, M, PY = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
rel = Path('ros2_yolo_ws/scripts/Image/sync_fusion_node.py')
src = (R / rel).read_bytes().decode('utf-8').replace('\r\n', '\n')
base = subprocess.run(['git', '-C', str(R), 'show', f'db0cc7b:{rel.as_posix()}'], capture_output=True, check=True).stdout.decode('utf-8').replace('\r\n', '\n')
muts = {
 'CONTROL_unmutated': ('', ''),
 'BASE_db0cc7b': None,
 'C1_first_tick_refused (Codex bug)': ("                            self.out_of_view_extended_logged.add(self.last_camera_fix)\n                        return False\n",
                                       "                            self.out_of_view_extended_logged.add(self.last_camera_fix)\n                        else:\n                            return False\n"),
 'X1_no_hard_cap': ("elif age > self.lidar_out_of_view_hard_max:", "elif False:"),
 'X2_no_gap_check': ("if not self.lidar_chain or self.scan_time - self.lidar_chain[-1][0] > LIDAR_CHAIN_MAX_GAP_S:\n                detail", "if not self.lidar_chain:\n                detail"),
 'X3_no_side_check': ("elif bearing * self.lidar_chain[-1][1] <= 0.0:", "elif False:"),
 'X4_no_jump_check': ("if moved > self.assist_speed * dt + 0.08:\n                    detail", "if False:\n                    detail"),
 'X5_no_closing_check': ("if history is None or abs(bearing) > abs(history[1]) - self.lidar_out_of_view_closing:", "if False:"),
 'X6_closing_without_history': ("if history is None or abs(bearing) >", "if history is not None and abs(bearing) >"),
 'X7_closing_threshold_zero': ("abs(history[1]) - self.lidar_out_of_view_closing:", "abs(history[1]):"),
 'X8_no_restart_after_gap': ("                self.lidar_chain = []\n            self.lidar_chain.append", "                pass\n            self.lidar_chain.append"),
 'X9_camera_fix_keeps_chain': ("        self.lidar_chain.clear()\n", ""),
 'X10_reused_scan_appended': ("self.scan_time > self.lidar_chain[-1][0]):", "self.scan_time >= self.lidar_chain[-1][0]):"),
 'X11_assist_not_stopped': ("        if self._out_of_view_stop(bearing, now, rng):\n            return None\n", ""),
 'X12_track_not_stopped': ("        if self._out_of_view_stop(bearing, now, rng):\n            return\n", ""),
}
survived = []
for name, m in muts.items():
    d = M / name.split()[0]
    if d.exists(): shutil.rmtree(d)
    shutil.copytree(R, d, ignore=shutil.ignore_patterns('.git', '__pycache__', 'logs', 'experiments'))
    if m is None: txt = base
    elif m == ('', ''): txt = src
    else:
        assert src.count(m[0]) == 1, (name, src.count(m[0]))
        txt = src.replace(*m)
    (d / rel).write_bytes(txt.encode('utf-8'))
    r = subprocess.run([PY, '-m', 'unittest', 'test_walk_up'], cwd=d / 'tests', capture_output=True, text=True)
    fails = sorted(set(re.findall(r'^(?:FAIL|ERROR): (\w+)', r.stderr, re.M)))
    print(name, '->', [l for l in r.stderr.splitlines() if l.startswith(('OK', 'FAILED'))][0], *fails, sep='\n   ')
    if not fails and not name.startswith('CONTROL'): survived.append(name)
print('SURVIVED', survived)

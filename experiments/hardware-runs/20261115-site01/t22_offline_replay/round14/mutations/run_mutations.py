"""Round 14 mutations. Usage: run_mutations.py REPO WORKDIR PY. Each mutant must fail >= 1 test of test_walk_up."""
import re, shutil, subprocess, sys
from pathlib import Path
R, M, PY = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
rel = Path('ros2_yolo_ws/scripts/Image/sync_fusion_node.py')
src = (R / rel).read_bytes().decode('utf-8').replace('\r\n', '\n')
base = subprocess.run(['git', '-C', str(R), 'show', f'4e17875:{rel.as_posix()}'], capture_output=True, check=True).stdout.decode('utf-8').replace('\r\n', '\n')
muts = {
 'CONTROL_unmutated': ('', ''),
 'BASE_4e17875': None,
 'F1_far_box_ignored_outright': ("                            or self._rejected_box_confirmed(ty, bearing):", "                            or False:"),
 'F2_unremembered_far_box_waits': ("if dist <= pr + self.lidar_conflict_behind or not remembered \\\n", "if dist <= pr + self.lidar_conflict_behind \\\n"),
 'F3_near_box_must_be_confirmed_too': ("if dist <= pr + self.lidar_conflict_behind or not remembered \\\n", "if not remembered \\\n"),
 'F4_no_behind_margin': ("if dist <= pr + self.lidar_conflict_behind or not", "if dist <= pr or not"),
 'F5_margin_doubled': ("if dist <= pr + self.lidar_conflict_behind or not", "if dist <= pr + 2 * self.lidar_conflict_behind or not"),
 'F6_same_frame_confirms': ("return any(other_t != t_box and abs(other_t - t_box)", "return any((other_t != t_box or other_b != box_bearing) and abs(other_t - t_box)"),
 'F7_no_time_window': ("other_t != t_box and abs(other_t - t_box) <= self.lidar_conflict_confirm\n", "other_t != t_box\n"),
 'F8_no_bearing_window': ("                   and abs(other_b - box_bearing) <= self.lidar_conflict_sep\n                   for other_t", "                   for other_t"),
 'F9_only_ranged_boxes_confirm': ("                   for other_t, other_b, _ in self.rejected_camera_boxes)", "                   for other_t, other_b, other_r in self.rejected_camera_boxes if math.isfinite(other_r))"),
 'F10_logged_every_time': ("                        self.far_box_logged.add(self.last_camera_fix)\n", ""),
 'F11_far_box_not_remembered': ("                self.rejected_camera_boxes.append((ty, bearing, remembered_range))\n                remembered = True", "                remembered = True"),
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

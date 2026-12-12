import sys, shutil, subprocess, re
from pathlib import Path
R, M, PY = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
node_rel = Path('ros2_yolo_ws/scripts/Image/sync_fusion_node.py')
src = (R / node_rel).read_bytes().decode('utf-8')
base = (M / 'base_1cf69aa.py').read_bytes().decode('utf-8')
muts = {
 'BASE_1cf69aa': None,
 'M1_prev_never_set': ("self.prev_camera_bearing = old_bearing if old_fix is not None and ty - old_fix <= 1.0 else None", "self.prev_camera_bearing = None"),
 'M2_no_1s_window': ("self.prev_camera_bearing = old_bearing if old_fix is not None and ty - old_fix <= 1.0 else None", "self.prev_camera_bearing = old_bearing if old_fix is not None else None"),
 'MD_no_deadband': ("if abs(delta) >= self.lidar_covered_motion_deadband:", "if delta != 0.0:"),
 'MF_no_covered_filter': ("                far = [p for p in far if abs(p[0] - self.last_camera_bearing) <= self.lidar_conflict_sep", "                far = [p for p in far if True or abs(p[0] - self.last_camera_bearing) <= self.lidar_conflict_sep"),
 'MS_no_covered_speed': ("            if moved > limit:", "            if False and moved > limit:"),
 'MO_no_out_of_view': ("        if abs(bearing) <= math.radians(self.camera_hfov_deg / 2.0):\r\n            return False", "        if True:\r\n            return False"),
 'MOT_out_of_view_assist_only': ("            return\r\n        if self._out_of_view_stop(bearing, now):\r\n            return", "            return\r\n        if False:\r\n            return"),
 'MA_no_ref_cap': ("min(max(0.0, now - last[0]), self.lidar_assist_ref_max)", "max(0.0, now - last[0])"),
}
for name, m in muts.items():
    d = M / name
    if d.exists(): shutil.rmtree(d)
    shutil.copytree(R, d, ignore=shutil.ignore_patterns('.git', '__pycache__'))
    if m is None:
        txt = base
    else:
        assert src.count(m[0]) == 1, (name, src.count(m[0]))
        txt = src.replace(m[0], m[1])
    (d / node_rel).write_bytes(txt.encode('utf-8'))
    r = subprocess.run([PY, '-m', 'unittest', 'test_walk_up'], cwd=d / 'tests', capture_output=True, text=True)
    fails = sorted(set(re.findall(r'^(?:FAIL|ERROR): (\w+)', r.stderr, re.M)))
    last = [l for l in r.stderr.splitlines() if l.startswith(('Ran', 'OK', 'FAILED'))]
    print(name, last, *fails, sep='\n   ')

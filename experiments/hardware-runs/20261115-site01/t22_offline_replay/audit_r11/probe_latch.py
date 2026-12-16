"""Audit r11: what clears a memory-track latch (1cf69aa). Usage: probe_latch.py EXPORT_ROOT"""
import math, sys
sys.path.insert(0, sys.argv[1] + '/tests')
import test_walk_up as T
R = math.radians
f = (640 / 2) / math.tan(R(35))
cx = lambda deg: int(round(320 - f * math.tan(R(deg))))
def latched():
    _, n = T.make_node(lidar_assist=False)
    n.lidar_angles = [0.0]; n.box_range_from_scan = False; n.max_dt = 10.0
    n.buf_lidar.append((1.0, [0.8]))
    n.try_sync_from_yolo(1.0, cx(0.0), 240, 4)          # lock-on at 0.8 m, centre
    n._set_camera_lidar_conflict(True, 'memory-track', R(20), math.inf, R(48.5), age=0.27, distance=0.3, newest=True)
    return n
for label, t, deg, rng in [('box 1.0 s later, at the target\'s LiDAR bearing 48 deg (outside FOV: no box possible)', None, None, None),
                           ('box at +20 deg 0.9 m, 1.2 s later (gate still locked, far from prediction)', 2.2, 20.0, 0.9),
                           ('box at 0 deg 0.8 m, 1.5 s later (near the prediction)', 2.5, 0.0, 0.8),
                           ('box at 0 deg 1.3 m, 7 s later (gate unlocked, outside the lock window)', 8.0, 0.0, 1.3),
                           ('box at 0 deg 0.8 m, 7 s later (gate unlocked, inside the lock window)', 8.0, 0.0, 0.8)]:
    n = latched()
    if t is not None:
        n.buf_lidar.append((t, [rng]))
        n.try_sync_from_yolo(t, cx(deg), 240, 4)
    print(f'{label}: latch={n.camera_lidar_conflict} locked={n.gate.locked} last_fix={n.last_camera_fix}')

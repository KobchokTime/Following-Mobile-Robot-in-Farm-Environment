import sys, math, random
sys.path.insert(0, 'C:/Users/Time/.codex/worktrees/t22-edge-track/tests')
import test_walk_up as T
R = math.radians
# U1 fuzz: any usable box => conflict; adding a box never removes a conflict
_, node = T.make_node(lidar_assist=False)
half = R(35)
def usable(boxes, lb):
    out = []
    for t, b, r in boxes:
        if abs(b) >= half or abs(b - lb) <= node.lidar_conflict_sep: continue
        if not math.isfinite(r) and not any(o[0] != t and abs(o[0]-t) <= node.lidar_conflict_confirm and abs(o[1]-b) <= node.lidar_conflict_sep for o in boxes): continue
        out.append((t, b, r))
    return out
rng = random.Random(1); bad = mono = 0
for _ in range(20000):
    n = rng.randint(0, 5)
    boxes = [(round(1.0 + rng.random(), 2), R(rng.uniform(-40, 40)), rng.choice([math.inf, rng.uniform(0.5, 3)])) for _ in range(n)]
    lb = R(rng.uniform(-60, 60)); lr = rng.choice([rng.uniform(0.5, 2), math.nan, math.inf, None])
    node.last_camera_fix = 0.9; node.rejected_camera_boxes = list(boxes)
    c = node._rejected_box_conflicts(2.0, lb, lidar_range=lr)
    if bool(c) != bool(usable(boxes, lb)): bad += 1
    extra = (round(1.0 + rng.random(), 2), R(rng.uniform(-40, 40)), rng.choice([math.inf, rng.uniform(0.5, 3)]))
    node.rejected_camera_boxes = list(boxes) + [extra]
    c2 = node._rejected_box_conflicts(2.0, lb, lidar_range=lr)
    if c and not c2: mono += 1
print('U1 fuzz mismatches', bad, 'monotonicity violations', mono)

# U2 assist-mediated drift: camera fix +3 deg, frames missing, prediction drifted to +26 deg, an isolated
# cluster at +28 deg (post/bystander), the person unseen at -22 deg. No rejected boxes.
_, n = T.make_node()
n.gate.accept(0.0, R(3), 1.0); n.gate.accept(1.0, R(3), 1.0)
n.gate.bearing, n.gate.range, n.gate.t = R(3), 1.0, 1.0
n.gate.bearing_rate, n.gate.range_rate = R(46), 0.0   # drifts to ~ +26 deg at t=1.5 (E6 had +27.9 by drift)
n.last_camera_fix, n.last_camera_bearing = 1.0, R(3)
n.last_target = (300, 240, 4, 1.0); n.recent_ranges = [(1.0, 1.0)]
n.now_sec = lambda: 1.5
n.scan_points = [(R(b / 2), 1.0) for b in range(52, 63)] + [(R(b / 2), 1.0) for b in range(-50, -38)]
n.scan_time = 1.5
print('U2 predicted', [round(math.degrees(x), 1) if i == 0 else round(x, 2) for i, x in enumerate(n.gate._predict(1.5))])
a = n.assist_with_lidar()
print('U2 assist ->', a and (round(math.degrees(a[0]), 1), round(a[1], 2)), 'assist_last', n.assist_last and round(math.degrees(n.assist_last[1]), 1))
n.track_with_lidar(a)
print('U2 published', n.published[-1:] , 'guard logs', [l for l in n.logs if 'last-fix' in l])

# U4 lidar_edge_deg >= hfov/2: no validation, edge_rad < 0, guard exemption covers every same-side outward jump
try:
    _, m = T.make_node(lidar_edge_deg=36.0, lidar_assist=False)
    print('U4 constructed, edge_rad deg', round(math.degrees(m.edge_rad), 2))
    m.gate.accept(0.0, 0.0, 0.9); m.gate.bearing, m.gate.range, m.gate.t = R(30), 0.9, 2.0
    m.gate.bearing_rate = m.gate.range_rate = 0.0
    m.last_camera_fix, m.last_camera_bearing = 1.53, R(2.0); m.last_target = (320, 240, 4, 0.9)
    m.now_sec = lambda: 2.0; m.scan_points = [(R(b), 0.9) for b in range(24, 37)]; m.scan_time = 2.0
    m.track_with_lidar()
    print('U4 fix +2 -> cluster ~+30: published', bool(m.published), [l for l in m.logs if 'last-fix' in l])
except Exception as e:
    print('U4 exception', type(e).__name__, e)
# U4b: same with default edge_deg for contrast
_, m = T.make_node(lidar_assist=False)
m.gate.accept(0.0, 0.0, 0.9); m.gate.bearing, m.gate.range, m.gate.t = R(30), 0.9, 2.0
m.gate.bearing_rate = m.gate.range_rate = 0.0
m.last_camera_fix, m.last_camera_bearing = 1.53, R(2.0); m.last_target = (320, 240, 4, 0.9)
m.now_sec = lambda: 2.0; m.scan_points = [(R(b), 0.9) for b in range(24, 37)]; m.scan_time = 2.0
m.track_with_lidar()
print('U4b default: published', bool(m.published), [l for l in m.logs if 'last-fix' in l])

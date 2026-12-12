"""Audit r11 unit-level probes against an exported tree (default: 1cf69aa export). Read-only, no ROS.
Usage: probe_r11.py EXPORT_ROOT"""
import math, sys
sys.path.insert(0, sys.argv[1] + '/tests')
import test_walk_up as T
R, Dg = math.radians, math.degrees
person = T.person

def covered_node(clusters, prev_deg=9.3, last_deg=3.0, pb_deg=3.0, t_now=1.9, assist=False):
    """test_walk_up._covered_motion_node geometry: last camera fix +3 deg at 0.95 m, gate range run out
    to 1.45 m, the person's own return at +3 deg 0.95 m reads as a cover. clusters: list of (deg, range)."""
    _, n = T.make_node(lidar_assist=assist)
    n.gate.accept(0.0, R(last_deg), 0.95)
    n.gate.bearing, n.gate.range, n.gate.t = R(pb_deg), 1.45, 1.7
    n.gate.bearing_rate = n.gate.range_rate = 0.0
    n.last_camera_fix, n.last_camera_bearing = 1.53, R(last_deg)
    n.prev_camera_bearing = None if prev_deg is None else R(prev_deg)
    n.last_target = (320, 240, 4, 0.95)
    n.recent_ranges = [(1.53, 0.95)]
    n.now_sec = lambda: t_now
    pts = [(R(last_deg), 0.95)]
    for deg, rg in clusters:
        pts += [(R(deg + k), rg) for k in range(-4, 5)]
    n.scan_points = sorted(pts)
    n.scan_time = t_now
    return n

def pub_deg(n):
    if not n.published:
        return None
    cx = n.published[-1][0]
    f = (640 / 2) / math.tan(R(35))
    return round(Dg(math.atan2(320 - cx, f)), 1)

def logs(n, key):
    return [l for l in n.logs if key in l]

print('== Q1 covered-motion guard edges (1cf69aa) ==')
for label, kw in [('a. prev=+9.3 (motion -6.3), cluster +36.7 (against)', dict(clusters=[(36.7, 1.3)])),
                  ('b. prev=None (single recent fix), cluster +36.7', dict(clusters=[(36.7, 1.3)], prev_deg=None)),
                  ('c. prev=-3.3 (motion +6.3), cluster +36.7 (same spurious cluster, camera moved the other way)',
                   dict(clusters=[(36.7, 1.3)], prev_deg=-3.3)),
                  ('d. stationary camera prev=+3.0, cluster +36.7', dict(clusters=[(36.7, 1.3)], prev_deg=3.0)),
                  ('e. stationary camera prev=+3.0, cluster -25 (legit exit, either side)', dict(clusters=[(-25.0, 1.3)], prev_deg=3.0)),
                  ('f. jitter prev=+3.1 (motion -0.1 deg), cluster +30', dict(clusters=[(30.0, 1.3)], prev_deg=3.1)),
                  ('g. jitter prev=+2.9 (motion +0.1 deg), cluster +30', dict(clusters=[(30.0, 1.3)], prev_deg=2.9)),
                  ('h. cluster exactly +23.0 (20.0 from last), against', dict(clusters=[(23.0, 1.3)])),
                  ('i. cluster +23.5 (20.5 from last), against', dict(clusters=[(23.5, 1.3)]))]:
    n = covered_node(**kw)
    n.track_with_lidar()
    print(f'{label}: covered={n.covered_fix == n.last_camera_fix} published_deg={pub_deg(n)} '
          f'covered-motion logs={len(logs(n, "covered-motion"))} gate_t={n.gate.t} latch={n.camera_lidar_conflict}')

print('-- Q1 starvation: refused cluster nearer the prediction than a valid with-motion cluster, 47 ticks (4.7 s)')
n = covered_node(clusters=[(26.0, 1.3), (-21.0, 1.3)])
pubs = 0
for k in range(47):
    t = 1.9 + 0.1 * k
    if t - n.last_camera_fix > n.lidar_max:
        break
    n.now_sec = lambda t=t: t
    n.scan_time = t
    before = len(n.published)
    n.track_with_lidar()
    pubs += len(n.published) - before
print(f'   ticks={k + 1} publishes={pubs} covered-motion log lines={len(logs(n, "covered-motion"))} gate_t={n.gate.t} '
      f'(the -21 deg cluster alone would publish:', end=' ')
m = covered_node(clusters=[(-21.0, 1.3)]); m.track_with_lidar(); print(pub_deg(m), ')')

print('-- Q1 creep on the against side: +18 then +23 then +28 then +33 (each tick, gate follows accepted ones)')
n = covered_node(clusters=[(18.0, 1.3)])
for k, deg in enumerate((18.0, 23.0, 28.0, 33.0)):
    t = 1.9 + 0.1 * k
    n.now_sec = lambda t=t: t
    n.scan_points = sorted([(R(3.0), 0.95)] + [(R(deg + j), 1.3) for j in range(-4, 5)])
    n.scan_time = t
    b = len(n.published)
    n.track_with_lidar()
    print(f'   cluster {deg:+.0f}: published={len(n.published) > b} pub_deg={pub_deg(n) if len(n.published) > b else None} pb={Dg(n.gate._predict(t)[0]):.1f}')

print('-- Q1 with-motion side is unguarded in covered mode: prev=-3.3 (motion +6.3), clusters walk +30, +60 (40 deg window)')
n = covered_node(clusters=[(30.0, 1.3)], prev_deg=-3.3)
for k, deg in enumerate((30.0, 45.0, 60.0)):
    t = 1.9 + 0.1 * k
    n.now_sec = lambda t=t: t
    n.scan_points = sorted([(R(3.0), 0.95)] + [(R(deg + j), 1.3) for j in range(-4, 5)])
    n.scan_time = t
    b = len(n.published)
    n.track_with_lidar()
    print(f'   cluster {deg:+.0f}: published={len(n.published) > b} logs={[l[:40] for l in n.logs if "CONFLICT" in l]}')

print('\n== Q4 prev_camera_bearing bookkeeping through try_sync_from_yolo ==')
f = (640 / 2) / math.tan(R(35))
cx = lambda deg: int(round(320 - f * math.tan(R(deg))))
for gap in (0.5, 1.0, 1.0 + 1e-9, 1.2):
    _, n = T.make_node(lidar_assist=False)
    n.lidar_angles = [0.0]
    n.buf_lidar.append((0.0, [0.9]))
    n.buf_lidar.append((1.53, [0.9]))
    n.buf_lidar.append((1.53 + gap, [0.9]))
    n.box_range_from_scan = False
    n.max_dt = 10.0
    n.try_sync_from_yolo(1.53, cx(3.0), 240, 4)
    first = (n.last_camera_fix, n.prev_camera_bearing)
    n.try_sync_from_yolo(1.53 + gap, cx(4.0), 240, 4)
    print(f'gap {gap!r}: fix1 accepted={first[0]} prev after 2nd fix={None if n.prev_camera_bearing is None else round(Dg(n.prev_camera_bearing), 2)} '
          f'last={round(Dg(n.last_camera_bearing), 2)} fix2 accepted={n.last_camera_fix == 1.53 + gap}')
# float: 2.53 - 1.53 vs 1.0
print('float check: (1.53 + 1.0) - 1.53 <= 1.0 ->', (1.53 + 1.0) - 1.53 <= 1.0, '; 2.53 - 1.53 <= 1.0 ->', 2.53 - 1.53 <= 1.0)

print('\n== Q2 assist residual (1cf69aa): auditor r10 probe U2, person unseen at -22 deg ==')
_, n = T.make_node()
n.gate.accept(0.0, R(3), 1.0); n.gate.accept(1.0, R(3), 1.0)
n.gate.bearing, n.gate.range, n.gate.t = R(3), 1.0, 1.0
n.gate.bearing_rate, n.gate.range_rate = R(46), 0.0
n.last_camera_fix, n.last_camera_bearing = 1.0, R(3)
n.last_target = (300, 240, 4, 1.0); n.recent_ranges = [(1.0, 1.0)]
n.now_sec = lambda: 1.5
n.scan_points = [(R(b / 2), 1.0) for b in range(52, 63)] + [(R(b / 2), 1.0) for b in range(-50, -38)]
n.scan_time = 1.5
print('U2 predicted deg', round(Dg(n.gate._predict(1.5)[0]), 1))
a = n.assist_with_lidar()
print('U2 assist ->', a and (round(Dg(a[0]), 1), round(a[1], 2)))
n.track_with_lidar(a)
print('U2 published bearing deg', pub_deg(n), '(target actually at -22: a LEFT turn command for a RIGHT target)')
# continue: 10 more scans, cluster stays, no camera
cnt = 0
for k in range(1, 40):
    t = 1.5 + 0.1 * k
    n.now_sec = lambda t=t: t; n.scan_time = t
    b = len(n.published)
    n.track_with_lidar(n.assist_with_lidar())
    cnt += len(n.published) - b
print(f'U2 further publishes over 3.9 s with no camera box: {cnt}; latch={n.camera_lidar_conflict}')
# now a camera box of the real target at -22 arrives
n.buf_lidar.append((5.45, [1.0])); n.lidar_angles = [R(-22)]; n.box_range_from_scan = False; n.max_dt = 10
n.try_sync_from_yolo(5.45, cx(-22.0), 240, 4)
print('U2 target box at -22 arrives: latch=', n.camera_lidar_conflict, [l for l in n.logs if 'CONFLICT] on' in l][-1:])

print('\n-- Q2 bound: max single-scan assist step from the last fix (speed check 1.5 m/s*dt+0.08, same range), deg')
for dt in (0.1, 0.2, 0.3, 0.5, 1.0):
    row = []
    for r in (0.7, 1.0, 1.5, 2.0, 3.0):
        d = min(1.5 * dt + 0.08, 2 * r)
        row.append(f'r={r}:{Dg(2 * math.asin(min(1.0, d / (2 * r)))):.1f}')
    print(f'   dt={dt}s', ' '.join(row))
print('   window about the prediction atan2(0.35,pr):', ' '.join(f'pr={r}:{Dg(math.atan2(0.35, r)):.1f}' for r in (0.7, 1.0, 1.5, 2.0, 3.0)))

print('\n== Q3 edge_exit source on equal timestamps ==')
_, n = T.make_node(lidar_assist=False)
n.gate.accept(0.0, R(3), 0.9); n.gate.accept(1.5, R(30), 0.9)
n.gate.bearing, n.gate.range, n.gate.t = R(55), 0.9, 2.0
n.gate.bearing_rate = n.gate.range_rate = 0.0
n.last_camera_fix, n.last_camera_bearing = 1.5, R(30)
n.assist_last = (1.5, R(30), 0.9)   # same time as the camera fix
n.last_target = (320, 240, 4, 0.9)
n.now_sec = lambda: 2.0
n.scan_points = [(R(55 + k), 0.9) for k in range(-7, 8)]; n.scan_time = 2.0
n.track_with_lidar()
print('equal times, camera +30 / assist +30, cluster +55: published', bool(n.published), logs(n, 'edge-exit'))
n2 = T.make_node(lidar_assist=False)[1]
n2.gate.accept(0.0, R(3), 0.9); n2.gate.bearing, n2.gate.range, n2.gate.t = R(55), 0.9, 2.0
n2.gate.bearing_rate = n2.gate.range_rate = 0.0
n2.last_camera_fix, n2.last_camera_bearing = 1.5, R(30)
n2.assist_last = (1.5, R(3), 0.9)   # same time, assist inward
n2.last_target = (320, 240, 4, 0.9); n2.now_sec = lambda: 2.0
n2.scan_points = [(R(55 + k), 0.9) for k in range(-7, 8)]; n2.scan_time = 2.0
n2.track_with_lidar()
print('equal times, camera +30 / assist +3, cluster +55: published', bool(n2.published), '(camera wins the tie)')

print('\n== Q7 log flood: covered-motion and last-fix lines per fix over a 5 s outage, cluster flipping sides ==')
n = covered_node(clusters=[(36.7, 1.3)])
for k in range(34):
    t = 1.9 + 0.1 * k
    deg = 36.7 if k % 2 == 0 else -36.7
    n.now_sec = lambda t=t: t; n.scan_time = t
    n.scan_points = sorted([(R(3.0), 0.95)] + [(R(deg + j), 1.3) for j in range(-4, 5)])
    n.track_with_lidar()
print('   covered-motion lines', len(logs(n, 'covered-motion')), 'COVER lines', len(logs(n, '[COVER]')), 'publishes', len(n.published),
      'set sizes', len(n.covered_motion_logged), len(n.cover_logged), len(n.last_fix_guard_logged), len(n.edge_exit_logged))

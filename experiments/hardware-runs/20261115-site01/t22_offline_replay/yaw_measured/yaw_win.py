"""Scan-matched rotation over chosen windows (seconds after the bag's first /cmd_vel), accumulated in ~0.3 s
steps so no step aliases. Prints rotation rate and the commanded |wz| over the window.
Usage: yaw_win.py BAG a1:b1 a2:b2 ...
"""
import math, sys
import numpy as np
from rosbags.rosbag2 import Reader
from rosbags.typesys import Stores, get_typestore


def rot(r1, r2, inc, maxdeg=30):
    n = min(len(r1), len(r2))
    a = np.where(np.isfinite(r1[:n]) & (r1[:n] > 0.1), r1[:n], np.nan)
    b = np.where(np.isfinite(r2[:n]) & (r2[:n] > 0.1), r2[:n], np.nan)
    best, bc = 0, 9.0
    for s in range(-int(math.radians(maxdeg) / inc), int(math.radians(maxdeg) / inc) + 1):
        d = np.abs(a - np.roll(b, s)); ok = np.isfinite(d)
        if ok.sum() > n // 3:
            c = float(np.mean(np.minimum(d[ok], 0.5)))
            if c < bc:
                best, bc = s, c
    return best * inc


ts = get_typestore(Stores.ROS2_HUMBLE)
bag = sys.argv[1]
cmd, scans = [], []
with Reader(bag) as r:
    conns = [c for c in r.connections if c.topic in ("/cmd_vel", "/scan")]
    for c, t, raw in r.messages(connections=conns):
        msg = ts.deserialize_cdr(raw, c.msgtype)
        if c.topic == "/cmd_vel":
            cmd.append((t * 1e-9, msg.linear.x, msg.angular.z))
        else:
            scans.append((t * 1e-9, np.asarray(msg.ranges, float), msg.angle_increment))
t0 = cmd[0][0]
st = np.asarray([s[0] for s in scans]) - t0
for w in sys.argv[2:]:
    a, b = map(float, w.split(":"))
    idx = [i for i in range(len(st)) if a <= st[i] <= b]
    steps, total, last = [], 0.0, idx[0]
    for i in idx[1:]:
        if st[i] - st[last] >= 0.3 or i == idx[-1]:
            d = rot(scans[last][1], scans[i][1], scans[last][2])
            total += d; steps.append(round(math.degrees(d), 1)); last = i
    dt = st[idx[-1]] - st[idx[0]]
    cw = [abs(c[2]) for c in cmd if a <= c[0] - t0 <= b]
    cv = [c[1] for c in cmd if a <= c[0] - t0 <= b]
    print(f"{w}: scan {math.degrees(total):+.1f} deg in {dt:.2f} s = {abs(total) / dt:.3f} rad/s; "
          f"cmd |wz| {min(cw, default=0):.2f}-{max(cw, default=0):.2f}, vx {min(cv, default=0):+.2f}..{max(cv, default=0):+.2f}; steps {steps}")

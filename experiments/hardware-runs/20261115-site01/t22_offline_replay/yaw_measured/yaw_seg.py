"""Scan-based yaw rate over commanded-turn segments (longer baseline than scan pairs).

A segment is a run of /cmd_vel messages with the same |wz| (> 0.1), |vx| < 0.15, gaps < 0.5 s, lasting at least
0.4 s. Rotation is measured between the scan nearest segment start + 0.25 s (after the ramp) and the scan
nearest the segment end, as the circular shift that minimises the mean clipped range difference (search
+-70 deg). Pair-to-pair estimates are quantised at one beam per scan period (~0.17 rad/s), so this uses the
whole segment. Also idle segments (wz == 0 and vx == 0 for >= 1 s) as a noise floor.
Usage: yaw_seg.py ROOT OUT_JSON
"""
import json, math, sys
from pathlib import Path
import numpy as np
from rosbags.rosbag2 import Reader
from rosbags.typesys import Stores, get_typestore

root = Path(sys.argv[1]); out = Path(sys.argv[2])
ts = get_typestore(Stores.ROS2_HUMBLE)


def rot(r1, r2, inc, maxdeg=70):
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
    return best * inc, bc


rows = []
for m in sorted(root.rglob("metadata.yaml")):
    bag = m.parent
    if "robot_side" in bag.parts:
        continue
    cmd, scans = [], []
    with Reader(bag) as r:
        conns = [c for c in r.connections if c.topic in ("/cmd_vel", "/scan")]
        if {c.topic for c in conns} != {"/cmd_vel", "/scan"}:
            continue
        for c, t, raw in r.messages(connections=conns):
            msg = ts.deserialize_cdr(raw, c.msgtype)
            if c.topic == "/cmd_vel":
                cmd.append((t * 1e-9, msg.linear.x, msg.angular.z))
            else:
                scans.append((t * 1e-9, np.asarray(msg.ranges, float), msg.angle_increment))
    if not cmd or not scans:
        continue
    st = np.asarray([s[0] for s in scans])
    segs, cur = [], None
    for t, vx, wz in cmd:
        key = round(abs(wz), 2) if abs(vx) < 0.15 else None
        if cur and key == cur[2] and t - cur[1] < 0.5:
            cur[1] = t
        else:
            if cur:
                segs.append(cur)
            cur = [t, t, key, wz]
    if cur:
        segs.append(cur)
    for t0, t1, key, wz in segs:
        if key is None:
            continue
        t1 = t1 + 0.1  # last command holds until the next one
        if key > 0.1 and t1 - t0 >= 0.4:
            a, b = t0 + 0.25, t1
        elif key == 0 and t1 - t0 >= 1.0:
            a, b = t0, t1
        else:
            continue
        i, j = int(np.argmin(np.abs(st - a))), int(np.argmin(np.abs(st - b)))
        if j <= i:
            continue
        ang, c = rot(scans[i][1], scans[j][1], scans[i][2])
        dt = st[j] - st[i]
        rows.append({"bag": bag.parent.name if bag.name == "recording" else bag.name, "t": round(t0, 2),
                     "cmd_wz": round(wz, 2), "dur": round(dt, 2), "scan_wz": round(abs(ang) / dt, 3),
                     "ratio": round(abs(ang) / dt / key, 3) if key else None, "fit": round(c, 3)})
out.write_text(json.dumps(rows, indent=1), encoding="utf-8")
by = {}
for r in rows:
    by.setdefault(abs(r["cmd_wz"]), []).append(r)
for k in sorted(by):
    v = by[k]
    w = np.asarray([r["scan_wz"] for r in v])
    print(f"|cmd wz| {k}: segments {len(v)}, scan |wz| median {np.median(w):.3f}, min {w.min():.3f}, max {w.max():.3f}"
          + (f", ratio median {np.median([r['ratio'] for r in v]):.3f}" if k else ""))
for r in rows:
    if r["cmd_wz"]:
        print(" ", r)

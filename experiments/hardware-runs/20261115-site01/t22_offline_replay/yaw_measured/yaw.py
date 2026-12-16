"""Measured yaw rate on the robot day (2026-11-15, site01), offline.

Sources in the bags:
  - /odom (ZLAC wheel encoders via the joystick bridge), only in the SLAM bag (joystick driving)
  - /scan in the same bag: rotation between consecutive scans by circular cross-correlation (independent of the
    wheels; valid while the robot mostly rotates, so it is used only as a cross-check where |wz_odom| is large)
  - /cmd_vel in every bag (commanded, not measured)
Usage: yaw.py ROOT OUT_JSON
"""
import json, math, sys
from pathlib import Path
import numpy as np
from rosbags.rosbag2 import Reader
from rosbags.typesys import Stores, get_typestore

root = Path(sys.argv[1]); out = Path(sys.argv[2])
ts = get_typestore(Stores.ROS2_HUMBLE)


def yaw_of(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def pct(a, ps=(50, 90, 95, 99, 100)):
    a = np.abs(np.asarray(a, float))
    return {f"p{p}": round(float(np.percentile(a, p)), 3) for p in ps} if len(a) else {}


res = {"cmd_vel": {}, "odom": None}
for m in sorted(root.rglob("metadata.yaml")):
    bag = m.parent
    if "robot_side" in bag.parts:
        continue
    name = str(bag.relative_to(root))
    odom, cmd, scans = [], [], []
    with Reader(bag) as r:
        conns = [c for c in r.connections if c.topic in ("/odom", "/cmd_vel", "/scan")]
        for c, t, raw in r.messages(connections=conns):
            msg = ts.deserialize_cdr(raw, c.msgtype)
            if c.topic == "/cmd_vel":
                cmd.append((t * 1e-9, msg.linear.x, msg.angular.z))
            elif c.topic == "/odom":
                odom.append((t * 1e-9, yaw_of(msg.pose.pose.orientation), msg.twist.twist.angular.z, msg.twist.twist.linear.x))
            elif c.topic == "/scan" and any(True for _ in [0]):
                scans.append((t * 1e-9, np.asarray(msg.ranges, float), msg.angle_increment))
    if cmd:
        wz = [c[2] for c in cmd]; vx = [c[1] for c in cmd]
        res["cmd_vel"][name] = {"n": len(cmd), "abs_wz": pct(wz), "nonzero_wz": int(sum(abs(w) > 0.05 for w in wz)),
                                "max_vx": round(max(vx), 3), "min_vx": round(min(vx), 3)}
    if odom:
        o = np.asarray(odom)
        t, yaw, wz_tw, vx_tw = o[:, 0], np.unwrap(o[:, 1]), o[:, 2], o[:, 3]
        # pose-differenced yaw rate over ~0.2 s
        k = max(1, int(round(0.2 / np.median(np.diff(t)))))
        wz_pose = (yaw[k:] - yaw[:-k]) / (t[k:] - t[:-k])
        # yaw acceleration from the 0.2 s rates
        tm = (t[k:] + t[:-k]) / 2
        acc = np.diff(wz_pose) / np.diff(tm)
        # scan rotation cross-check
        sc = []
        for (t1, r1, inc), (t2, r2, _) in zip(scans, scans[1:]):
            dt = t2 - t1
            if not (0.02 < dt < 0.3):
                continue
            i = np.searchsorted(t, t1)
            if i >= len(t) or abs(wz_tw[min(i, len(t) - 1)]) < 0.3 or abs(vx_tw[min(i, len(t) - 1)]) > 0.1:
                continue
            n = min(len(r1), len(r2))
            a = np.where(np.isfinite(r1[:n]) & (r1[:n] > 0.1), r1[:n], np.nan)
            b = np.where(np.isfinite(r2[:n]) & (r2[:n] > 0.1), r2[:n], np.nan)
            maxs = int(math.radians(25) / inc)

            def cost(s):
                d = np.abs(a - np.roll(b, s))
                ok = np.isfinite(d)
                return float(np.mean(np.minimum(d[ok], 0.5))) if ok.sum() > n // 3 else 9.0
            best = min(range(-maxs, maxs + 1), key=cost)
            sc.append((t1, best * inc / dt, float(wz_tw[min(i, len(t) - 1)])))
        sc = np.asarray(sc) if sc else np.zeros((0, 3))
        cmd_a = np.asarray(cmd) if cmd else np.zeros((0, 3))
        # commanded vs measured while turning in place
        pairs = []
        for tc, vc, wc in cmd_a:
            j = np.searchsorted(tm, tc + 0.3)
            if abs(wc) > 0.1 and j < len(tm):
                pairs.append((wc, wz_pose[j]))
        pairs = np.asarray(pairs) if pairs else np.zeros((0, 2))
        res["odom"] = {
            "bag": name, "duration_s": round(float(t[-1] - t[0]), 1), "n": len(o),
            "abs_wz_twist": pct(wz_tw), "abs_wz_pose_0p2s": pct(wz_pose),
            "share_abs_wz_over": {str(x): round(float(np.mean(np.abs(wz_pose) > x)), 4) for x in (0.3, 0.5, 0.8, 1.0, 1.2)},
            "abs_yaw_accel_radps2": pct(acc),
            "scan_check": {"n": int(len(sc)),
                           "median_ratio_scan_over_odom": round(float(np.median(sc[:, 1] / sc[:, 2])), 3) if len(sc) else None,
                           "abs_wz_scan": pct(sc[:, 1]) if len(sc) else {}},
            "cmd_vs_measured_turning": {"n": int(len(pairs)),
                                        "median_ratio_measured_over_cmd": round(float(np.median(pairs[:, 1] / pairs[:, 0])), 3) if len(pairs) else None,
                                        "max_abs_cmd": round(float(np.max(np.abs(pairs[:, 0]))), 3) if len(pairs) else None},
        }
out.write_text(json.dumps(res, indent=1), encoding="utf-8")
print(json.dumps(res, indent=1))

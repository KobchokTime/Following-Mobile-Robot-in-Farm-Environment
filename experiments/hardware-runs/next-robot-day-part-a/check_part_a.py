#!/usr/bin/env python3
"""Per-run check for robot-day part A (bridge off). Run on the robot right after each recording.

    python3 check_part_a.py [RUN_DIR]      # default: newest folder in ~/robot_day_recordings

Gross-error check only, so a bad take is caught before moving on. The experiment numbers come from
tools/robot_day/analyze.py afterwards. Needs ROS 2 sourced (rosbag2_py).

Unlike 20261115-site01/run_check.py, it does not need a fusion lock: fusion only locks on a person
0.5-1.0 m away within +-15 deg, so most E1 marks would never lock. It reads the YOLO boxes and the
raw /scan directly, with the 2026-11-15 LiDAR mount (offset 6.2 deg, sign -1).

Labels and what is checked:
    e1_b<deg>_d<m>    person seen in >= 50 % of frames; camera bearing within 8 deg of the mark;
                      LiDAR return at the camera bearing within 0.4 m of (mark - 0.2 m body radius)
    e3_d<m>_<front|back>  enough frames only; a low detection rate is a result, not a retake
    e4_...            two or more boxes in >= 50 % of frames
    t22ro_...         counts [CONFLICT] on/off lines in /rosout; run e6_check.py for wrong turns
    obs_...           flags any forward /cmd_vel while the front LiDAR clearance is < 0.45 m

Not yet run on a robot: written on 2026-12-02 without ROS on the laptop. If it crashes, fall back to
20261115-site01/run_check.py and e6_check.py and note it in the run log.
"""

import bisect
import json
import math
import re
import statistics
import sys
from pathlib import Path

import rosbag2_py
import yaml
from geometry_msgs.msg import Twist
from rcl_interfaces.msg import Log
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Int32MultiArray

HFOV_DEG = 70.0
LIDAR_OFFSET_DEG = 6.2      # 2026-11-15 remount, see 20261115-site01/lidar_mount_change.md
LIDAR_SIGN = -1.0
MIN_FRAMES = 30
MIN_SEEN_SHARE = 0.5
MAX_BEARING_ERR_DEG = 8.0
MAX_RANGE_ERR_M = 0.4
PERSON_RADIUS_M = 0.2
MATCH_WINDOW_DEG = 3.0
FRONT_HALF_DEG = 20.0
OBSTACLE_STOP_M = 0.45      # follow_stop_node obstacle_stop_m default
FORWARD_EPS = 0.02

TYPES = {"/yolo_frame": Int32MultiArray, "/scan": LaserScan, "/cmd_vel": Twist, "/rosout": Log}


def wrap_deg(a):
    return (a + 180.0) % 360.0 - 180.0


def camera_bearing_deg(cx, width):
    """Pinhole model of analyze.py / sync_fusion_node.py, left positive."""
    f = (width / 2.0) / math.tan(math.radians(HFOV_DEG) / 2.0)
    return math.degrees(math.atan2(width / 2.0 - cx, f))


def parse_frame(data):
    """[sec, nsec, width, height, n, (x1, y1, x2, y2, conf_milli, cb, cr) * n]"""
    width, n = data[2], data[4]
    boxes = [tuple(data[5 + 7 * i: 12 + 7 * i]) for i in range(n)]
    return width, boxes


def largest(boxes):
    return max(boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))


def scan_points(msg):
    """Valid returns as (bearing deg, left positive, robot frame; range m)."""
    pts = []
    for i, r in enumerate(msg.ranges):
        if math.isfinite(r) and msg.range_min <= r <= msg.range_max and r > 0.0:
            a = LIDAR_SIGN * math.degrees(msg.angle_min + i * msg.angle_increment) + LIDAR_OFFSET_DEG
            pts.append((wrap_deg(a), r))
    return pts


def nearest_range(points, bearing, half_window):
    best = None
    for a, r in points:
        if abs(wrap_deg(a - bearing)) <= half_window and (best is None or r < best):
            best = r
    return best


def read_bag(bag, topics):
    storage = yaml.safe_load((bag / "metadata.yaml").read_text())["rosbag2_bagfile_information"]["storage_identifier"]
    reader = rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=str(bag), storage_id=storage), rosbag2_py.ConverterOptions("", ""))
    reader.set_filter(rosbag2_py.StorageFilter(topics=list(topics)))
    out = {t: [] for t in topics}
    while reader.has_next():
        topic, raw, t_ns = reader.read_next()
        out[topic].append((t_ns * 1e-9, deserialize_message(raw, TYPES[topic])))
    return out


def scan_at(scans, scan_times, t):
    """Latest scan at or before t (or the first one)."""
    i = bisect.bisect_right(scan_times, t) - 1
    return scans[max(i, 0)][1]


def main():
    root = Path.home() / "robot_day_recordings"
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else max(
        (p for p in root.iterdir() if (p / "recording.json").exists()), key=lambda p: p.stat().st_mtime)
    label = json.loads((run / "recording.json").read_text())["scenario"]
    bag = run / "recording"
    print(f"{run.name}  [{label}]")
    if not (bag / "metadata.yaml").exists():
        print("  NO BAG -> RETAKE")
        return 1

    msgs = read_bag(bag, TYPES.keys())
    frames = [(t, parse_frame(list(m.data))) for t, m in msgs["/yolo_frame"]]
    scans = [(t, scan_points(m)) for t, m in msgs["/scan"]]
    scan_times = [t for t, _ in scans]
    seen = [(t, w, b) for t, (w, b) in frames if b]
    multi = [1 for _, (_, b) in frames if len(b) >= 2]
    n = len(frames)
    share = len(seen) / n if n else 0.0
    print(f"  YOLO frames {n}, with a person {len(seen)} ({share:.0%}), with 2+ boxes {len(multi)}; scans {len(scans)}")

    problems = []
    if n < MIN_FRAMES:
        problems.append(f"only {n} YOLO frames")

    m1 = re.fullmatch(r"e1_b(-?\d+(?:\.\d+)?)_d(\d+(?:\.\d+)?)", label)
    if m1:
        tb, td = float(m1.group(1)), float(m1.group(2))
        if share < MIN_SEEN_SHARE:
            problems.append(f"person seen in {share:.0%} of frames")
        bearings, ranges = [], []
        for t, w, boxes in seen:
            x1, _, x2 = largest(boxes)[:3]
            b = camera_bearing_deg((x1 + x2) / 2.0, w)
            bearings.append(b)
            if scans:
                r = nearest_range(scan_at(scans, scan_times, t), b, MATCH_WINDOW_DEG)
                if r is not None:
                    ranges.append(r)
        b = statistics.median(bearings) if bearings else None
        r = statistics.median(ranges) if ranges else None
        print(f"  camera bearing median {'-' if b is None else f'{b:+.1f}'} deg (mark {tb:+.0f}), "
              f"LiDAR range at that bearing {'-' if r is None else f'{r:.2f}'} m (expect ~{td - PERSON_RADIUS_M:.1f})")
        if b is not None and abs(b - tb) > MAX_BEARING_ERR_DEG:
            problems.append(f"bearing {b:+.1f} deg vs mark {tb:+.0f}")
        if r is None:
            problems.append("no LiDAR return at the camera bearing")
        elif abs(r - (td - PERSON_RADIUS_M)) > MAX_RANGE_ERR_M:
            problems.append(f"range {r:.2f} m vs mark {td:.1f} m")

    elif re.fullmatch(r"e3_d\d+(?:\.\d+)?_(front|back)", label):
        dur = frames[-1][0] - frames[0][0] if n > 1 else 0.0
        print(f"  detection rate {share:.0%}, about {((n - 1) / dur) if dur > 0 else 0:.1f} frames/s (a low rate is a result)")

    elif label.startswith("e4_"):
        two = len(multi) / n if n else 0.0
        if two < MIN_SEEN_SHARE:
            problems.append(f"two people in only {two:.0%} of frames")

    elif label.startswith("t22ro_"):
        lines = [m.msg for _, m in msgs["/rosout"] if "[CONFLICT]" in m.msg]
        on = sum("[CONFLICT] on" in s for s in lines)
        off = sum("[CONFLICT] off" in s for s in lines)
        wz = [abs(m.angular.z) for _, m in msgs["/cmd_vel"]]
        print(f"  [CONFLICT] on {on}, off {off}; /cmd_vel {len(wz)} msgs, max |wz| {max(wz) if wz else 0:.2f}")
        for s in lines[:5]:
            print(f"    {s}")
        print("  now run: python3 ~/e6_check.py   (wrong-direction turns)")

    elif label.startswith("obs_"):
        bad, min_clear = [], None
        for t, m in msgs["/cmd_vel"]:
            if not scans:
                break
            front = [r for a, r in scan_at(scans, scan_times, t) if abs(a) <= FRONT_HALF_DEG]
            clear = min(front) if front else None
            if clear is not None:
                min_clear = clear if min_clear is None else min(min_clear, clear)
                if clear < OBSTACLE_STOP_M and m.linear.x > FORWARD_EPS:
                    bad.append((t, clear, m.linear.x))
        print(f"  min front clearance (+-{FRONT_HALF_DEG:.0f} deg) {'-' if min_clear is None else f'{min_clear:.2f}'} m; "
              f"forward commands inside {OBSTACLE_STOP_M} m: {len(bad)}")
        if min_clear is None or min_clear > OBSTACLE_STOP_M + 0.15:
            print("  the LiDAR never saw the object close in front (expected for obs_low_*)")
        if bad:
            t0 = frames[0][0] if frames else bad[0][0]
            for t, c, vx in bad[:5]:
                print(f"    t={t - t0:5.1f}s clearance {c:.2f} m, vx {vx:+.2f}")
            problems.append("forward command while an obstacle was inside the stop distance")

    print("  OK" if not problems else "  RETAKE / STOP: " + "; ".join(problems))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())

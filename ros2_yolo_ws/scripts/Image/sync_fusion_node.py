#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SyncFusionNode (updated stable version)
"""

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, QoSReliabilityPolicy, QoSHistoryPolicy, QoSDurabilityPolicy
from std_msgs.msg import Int32MultiArray, Float32MultiArray
from sensor_msgs.msg import LaserScan
from collections import deque
import math


LIDAR_CHAIN_MAX_GAP_S = 0.3
LIDAR_CLOSING_WINDOW_S = 0.5
LIDAR_TRACK_PERIOD_S = 0.1  # the timer that follows with the LiDAR


def camera_bearing_rad(cx, image_width, hfov_deg):
    """Bearing of image column cx in the robot frame (left positive), pinhole model."""
    f = (image_width / 2.0) / math.tan(math.radians(hfov_deg) / 2.0)
    return math.atan2(image_width / 2.0 - cx, f)


def nearest_sector(bearing, sector_angles):
    """Index of the LiDAR sector whose centre angle is closest to bearing (radians)."""
    if not sector_angles:
        return None
    return min(range(len(sector_angles)), key=lambda i: abs(sector_angles[i] - bearing))


def in_path(bearing, rng, half_width_m):
    """True if a return at (bearing, range) lies ahead within the robot's driving corridor."""
    return rng * math.cos(bearing) > 0.0 and abs(rng * math.sin(bearing)) <= half_width_m


def lidar_clusters(points, gap_m=0.15):
    """Group a scan, sorted by bearing, into clusters of neighbouring returns.

    Two neighbours belong together when their ranges differ by less than gap_m. Returns a list of
    (bearing of the middle return, closest range, length in metres from the first to the last return).
    """
    pts = sorted(points)
    clusters, cur = [], []
    for b, r in pts:
        if cur and (abs(r - cur[-1][1]) > gap_m or b - cur[-1][0] > math.radians(3.0)):
            clusters.append(cur)
            cur = []
        cur.append((b, r))
    if cur:
        clusters.append(cur)
    out = []
    for c in clusters:
        rmin = min(r for _, r in c)
        # straight-line distance between the first and last return, so depth counts too: a crop row
        # seen at an angle is long even when it spans a narrow angle
        (b0, r0), (b1, r1) = c[0], c[-1]
        width = math.hypot(r1 * math.cos(b1) - r0 * math.cos(b0), r1 * math.sin(b1) - r0 * math.sin(b0))
        out.append((c[len(c) // 2][0], rmin, width))
    return out


def lidar_track(points, pred_bearing, pred_range, window_rad, range_tol, width_m=(0.15, 0.8)):
    """Where the target is in a LiDAR scan, near its predicted bearing and range.

    points: (robot-frame bearing, range) pairs. Only person-sized clusters count (width_m), so a thin
    post or a long crop row is not taken for the target. Returns (bearing, range) of the cluster
    nearest the prediction, or None. Used while the target is outside the camera's view.
    """
    best, best_cost = None, None
    for b, r, w in lidar_clusters(points):
        db = abs((b - pred_bearing + math.pi) % (2.0 * math.pi) - math.pi)
        if db > window_rad or abs(r - pred_range) > range_tol or not (width_m[0] <= w <= width_m[1]):
            continue
        cost = (db / window_rad) ** 2 + ((r - pred_range) / range_tol) ** 2
        if best is None or cost < best_cost:
            best, best_cost = (b, r), cost
    return best


def box_range(points, bearing, margin_rad=math.radians(5.0)):
    """Range of the LiDAR cluster that belongs to a camera box at this bearing, or None.

    The cluster whose angular span covers the bearing; if none does (a box between two legs), the
    one whose edge is nearest, within margin_rad. A near person fills a wide angle, so the minimum of
    a fixed sector next to them is their range even for a box on someone far behind (T13 follow-up).
    A cluster beside the box is never preferred to the one the box looks at: a person crossing in
    front would otherwise lend their range to the target's box before they cover it. Only returns
    within margin_rad of the box (beyond the edge gap) count, so a long cluster (a person against a
    crop row) gives the range at the box, not the row's nearest point.
    """
    pts = sorted(points)
    best, best_gap = None, None
    start = 0
    for i in range(1, len(pts) + 1):
        if i < len(pts) and abs(pts[i][1] - pts[i - 1][1]) <= 0.15 and pts[i][0] - pts[i - 1][0] <= math.radians(3.0):
            continue
        c = pts[start:i]
        start = i
        gap = max(c[0][0] - bearing, bearing - c[-1][0], 0.0)
        if gap <= margin_rad and (best is None or gap < best_gap):
            # only the returns near the box: a person against a crop row chains into one long cluster
            best, best_gap = min(r for b, r in c if abs(b - bearing) <= gap + margin_rad), gap
    return best


def scan_crowded(points, box_bearing, box_rng, pred_bearing, pred_range, radius_m, spread_m=0.55, max_width_m=1.5):
    """True if the scan shows more than one person near the predicted target (T15 follow-up).

    Only for a box within radius_m of the predicted target, where the wider gate could take a stranger.
    The camera can miss the target's box, or send a stranger's box first in a frame; the scan has both
    people. The returns within radius_m of the prediction are one person if they span less than spread_m
    (a person seen from one side spans at most about 0.45 m); two people side by side span more. The box
    position itself is not compared with the returns: the camera is about 0.15 s behind the scan, so a
    target stepping sideways would look like a second person. Two people side by side chain into one
    cluster, so returns count one by one; returns in a cluster wider than max_width_m (a crop row, a
    wall) do not count.
    """
    bx, by = box_rng * math.cos(box_bearing), box_rng * math.sin(box_bearing)
    px, py = pred_range * math.cos(pred_bearing), pred_range * math.sin(pred_bearing)
    if math.hypot(bx - px, by - py) > radius_m:
        return False  # a box away from the target (a false box, a post)
    near = []
    pts = sorted(points)
    start = 0
    for i in range(1, len(pts) + 1):
        if i < len(pts) and abs(pts[i][1] - pts[i - 1][1]) <= 0.15 and pts[i][0] - pts[i - 1][0] <= math.radians(3.0):
            continue
        c = pts[start:i]
        start = i
        (b0, r0), (b1, r1) = c[0], c[-1]
        if math.hypot(r1 * math.cos(b1) - r0 * math.cos(b0), r1 * math.sin(b1) - r0 * math.sin(b0)) > max_width_m:
            continue
        for b, r in c:
            x, y = r * math.cos(b), r * math.sin(b)
            if math.hypot(x - px, y - py) <= radius_m:
                near.append((x, y))
    return any(math.hypot(x0 - x1, y0 - y1) >= spread_m for i, (x0, y0) in enumerate(near) for x1, y1 in near[i + 1:])


def scan_is_fresh(now, scan_time, max_age):
    """True if the latest scan arrived at most max_age seconds ago (a stopped LiDAR must not steer)."""
    return scan_time is not None and 0.0 <= now - scan_time <= max_age


def bearing_to_cx(bearing, image_width, hfov_deg):
    """Image column for a bearing (inverse of camera_bearing_rad), clamped to the image."""
    f = (image_width / 2.0) / math.tan(math.radians(hfov_deg) / 2.0)
    half = math.radians(hfov_deg) / 2.0
    b = max(-half, min(half, bearing))
    return int(round(min(image_width - 1, max(0, image_width / 2.0 - f * math.tan(b)))))


def bhattacharyya(a, b):
    """Overlap of two normalised histograms: 1 identical, 0 disjoint."""
    return sum(math.sqrt(max(0.0, x) * max(0.0, y)) for x, y in zip(a, b))


def parse_hist(values, bins=48):
    """The torso histogram after cb, cr in a camera message, normalised; None if absent or empty."""
    if len(values) < bins:
        return None
    h = [max(0.0, float(v)) for v in values[:bins]]
    total = sum(h)
    return [v / total for v in h] if total > 0 else None


def camera_lidar_conflict(camera_bearing, lidar_prediction, edge_rad, camera_half_fov):
    """An in-image box is across centre from a LiDAR prediction beyond the trackable edge."""
    return abs(camera_bearing) < camera_half_fov and abs(lidar_prediction) >= edge_rad \
        and camera_bearing * lidar_prediction <= 0


class TargetGate:
    """Keeps one person as the target when several are detected (Arena 3).

    The camera node publishes one message per person, with no identity. Each detection gets a cost
    against the target track: bearing and range against an alpha-beta prediction, plus the clothing
    clothing colour when the message carries it. Only a detection within the gate is the target. Colour
    is a soft cost, so shade or matching clothes leave the decision to geometry. The gates widen while
    the target is not seen, so it can be found again after a short loss.

    Colour is the Cb/Cr chroma and, when the camera sends one, the torso hue-saturation histogram,
    weighted hist_weight (0.25) against 1 - hist_weight. The histogram follows Kim, Suh and Kwon
    (2024): no brightness channel, and it is re-learned from the target's last hist_window boxes. A
    box is learned only if it is at least as close to the model as the boxes already learned, less
    hist_learn_slack, so one wrong pick does not teach the model the other person's colours.

    Hue keeps a blue top blue in shade, where Cb/Cr turns grey; Cb/Cr keeps black, grey and beige tops
    steady, where hue is noise. On video (experiments/identity/clothing_colour_videos) neither alone
    did well on both. A quarter histogram kept every held-out person as well as Cb/Cr alone did and
    still picked the blue top out in the lab clips; more histogram helped in a crowd but lost a black
    tee (weight_sweep.py).

    Re-acquisition, after Algorithm 1 of Kim, Suh and Kwon (2024): once the target has been unseen for
    reacquire_after_s, a detection is taken as the target again, and the track restarts there, when
    its colour matches the model (colour cost at most reacquire_colour_max), it lies within
    reacquire_bearing_deg of the predicted bearing, and it is where the target could have walked to:
    within reacquire_dist_m + reacquire_speed_mps x (time unseen) of the last place the target was
    seen, at most reacquire_dist_max_m (the paper's T_dist). Clothing alone cannot tell two people in
    the same clothes apart; the distance rule keeps a look-alike elsewhere in the scene out (T13). Only
    with a histogram: Cb/Cr alone cannot tell a blue top in shade from a grey one. The colour
    threshold was chosen on the same seven videos as hist_weight; it is not an identity guarantee.

    Close in, a small sideways step is a large angle (0.25 m is 20 deg at 0.7 m), so the bearing sigma is
    never tighter than lateral_sigma_m sideways: max(bearing_sigma_deg, lateral_sigma_m / range). From
    about 1.7 m out (0.15 m / 5 deg) this is the plain 5 deg; lateral_sigma_m 0 restores it everywhere.
    The wider gate applies only when the target is alone: if within ambiguity_window_s two boxes in one
    frame (ambiguity_frame_s) lay within ambiguity_radius_m of the predicted target and at least
    ambiguity_min_sep_m apart, someone else is close by and the plain 5 deg is kept, so a person beside
    the target is not taken when the target's own box is missed (T15).

    Lock-on uses the controller's start window: range 0.5-1.0 m, near the image centre.
    """

    def __init__(self, lock_range=(0.5, 1.0), lock_bearing_deg=15.0, bearing_sigma_deg=5.0,
                 range_sigma_m=0.15, chroma_sigma=15.0, gate=9.0, widen_per_s=1.0,
                 alpha=0.6, beta=0.2, chroma_rate=0.05, min_rate_dt=0.015, unlock_after_s=5.0,
                 hist_sigma=0.2, hist_window=10, hist_learn_slack=0.1, hist_weight=0.25,
                 reacquire_after_s=1.0, reacquire_colour_max=1.0, reacquire_bearing_deg=35.0,
                 reacquire_dist_m=0.8, reacquire_speed_mps=1.5, reacquire_dist_max_m=3.0,
                 lateral_sigma_m=0.15, ambiguity_window_s=1.0, ambiguity_radius_m=1.0,
                 ambiguity_min_sep_m=0.25, ambiguity_frame_s=0.03):
        self.lock_range = lock_range
        self.lock_bearing = math.radians(lock_bearing_deg)
        self.sb = math.radians(bearing_sigma_deg)
        self.sr = range_sigma_m
        self.lateral_sigma = lateral_sigma_m
        self.ambiguity_window = ambiguity_window_s
        self.ambiguity_radius = ambiguity_radius_m
        self.ambiguity_min_sep = ambiguity_min_sep_m
        self.ambiguity_frame = ambiguity_frame_s
        self.sc = chroma_sigma
        self.gate = gate
        self.widen_per_s = widen_per_s
        self.alpha, self.beta = alpha, beta
        self.chroma_rate = chroma_rate
        # Hellinger distance between histograms: about 0.2 for the same person, 0.5-0.7 for another
        self.hist_sigma = hist_sigma
        self.hist_window = hist_window
        self.hist_learn_slack = hist_learn_slack
        self.hist_weight = hist_weight  # share of the colour cost from the histogram; the rest from Cb/Cr
        self.reacquire_after_s = reacquire_after_s
        self.reacquire_colour_max = reacquire_colour_max
        self.reacquire_bearing = math.radians(reacquire_bearing_deg)
        self.reacquire_dist = reacquire_dist_m
        self.reacquire_speed = reacquire_speed_mps
        self.reacquire_dist_max = reacquire_dist_max_m
        # Two boxes on one person arrive within a frame; a rate from a ~1 ms step would blow up the
        # prediction and the target would never be accepted again, so such steps update position only.
        # 15 ms is under one frame even at 60 fps, so real frame-to-frame steps always update the rate.
        self.min_rate_dt = min_rate_dt
        # After this long with no fix the widened gates would take almost anything (a false box in
        # front of a post); start over from the lock-on window instead, like the controller does.
        self.unlock_after_s = unlock_after_s
        self.min_range = 0.3          # m: nobody is followed from nearer than this
        self.max_range_rate = 2.0     # m/s: faster than anyone walks towards or away from the robot
        self.reset()

    def reset(self):
        self.locked = False
        self.t = None
        self.bearing = self.bearing_rate = 0.0
        self.range = self.range_rate = 0.0
        self.chroma = None
        self.hists = []  # the target's last learned torso histograms (normalised)
        self.boxes = []  # (t, x, y) of recent boxes near the target, robot frame
        self.ambiguous_until = -math.inf  # someone else was beside the target until then

    def hist_model(self):
        return [sum(col) / len(self.hists) for col in zip(*self.hists)]

    def _learn_hist(self, hist):
        if not self.hists:
            self.hists = [hist]
            return
        model = self.hist_model()
        floor = min(bhattacharyya(h, model) for h in self.hists) - self.hist_learn_slack
        if bhattacharyya(hist, model) >= floor:
            self.hists = (self.hists + [hist])[-self.hist_window:]

    def _predict(self, t):
        # never nearer than min_range_m: boxes ranged off someone crossing in front drove the range rate so far
        # down that the prediction went negative and the target's own boxes were refused until the lock was
        # dropped (shade_crossing s0, predicted -0.25 m)
        dt = max(0.0, min(t - self.t, 1.0))
        return self.bearing + self.bearing_rate * dt, max(self.min_range, self.range + self.range_rate * dt)

    def _clamp_rates(self):
        self.range_rate = max(-self.max_range_rate, min(self.max_range_rate, self.range_rate))

    def cost(self, t, bearing, rng, chroma=None, hist=None):
        """Normalised squared distance of a detection from the target (inf before lock-on)."""
        if not self.locked:
            return math.inf
        pb, pr = self._predict(t)
        widen = 1.0 + self.widen_per_s * max(0.0, t - self.t - 0.2)
        sb = self.sb
        if t >= self.ambiguous_until:  # alone: never under lateral_sigma sideways
            sb = max(sb, self.lateral_sigma / max(0.3, (rng + pr) / 2.0))
        c = ((bearing - pb) / (sb * widen)) ** 2 + ((rng - pr) / (self.sr * widen)) ** 2
        return c + self.colour_cost(chroma, hist)

    def colour_cost(self, chroma=None, hist=None):
        """The colour part of the cost: Cb/Cr and, when both sides have one, the histogram."""
        c = 0.0
        w = self.hist_weight if hist is not None and self.hists else 0.0
        if w:
            d = math.sqrt(max(0.0, 1.0 - bhattacharyya(hist, self.hist_model())))
            c += w * (d / self.hist_sigma) ** 2
        if chroma is not None and self.chroma is not None:
            c += (1.0 - w) * ((chroma[0] - self.chroma[0]) ** 2 + (chroma[1] - self.chroma[1]) ** 2) / self.sc ** 2
        return c

    def _reacquire(self, t, bearing, rng, chroma, hist):
        """Take a lost target back by colour near its predicted bearing (see the class docstring)."""
        if hist is None or not self.hists or t - self.t < self.reacquire_after_s:
            return False
        pb, _ = self._predict(t)
        if abs(bearing - pb) > self.reacquire_bearing \
                or self.colour_cost(chroma, hist) > self.reacquire_colour_max:
            return False
        # where the target could have walked to since it was last seen (robot frame; the robot stops
        # or holds while the target is lost, so its own motion is small against this allowance)
        reach = min(self.reacquire_dist_max, self.reacquire_dist + self.reacquire_speed * (t - self.t))
        dx = rng * math.cos(bearing) - self.range * math.cos(self.bearing)
        dy = rng * math.sin(bearing) - self.range * math.sin(self.bearing)
        if math.hypot(dx, dy) > reach:
            return False
        self.t, self.bearing, self.range = t, bearing, rng
        self.bearing_rate = self.range_rate = 0.0
        self._learn_colour(chroma, hist)
        return True

    def _learn_colour(self, chroma, hist):
        if chroma is not None:
            if self.chroma is None:
                self.chroma = tuple(chroma)
            else:
                k = self.chroma_rate
                self.chroma = (self.chroma[0] + k * (chroma[0] - self.chroma[0]),
                               self.chroma[1] + k * (chroma[1] - self.chroma[1]))
        if hist is not None:
            self._learn_hist(hist)

    def accept_lidar(self, t, bearing, rng):
        """Update the track from a LiDAR-only fix (the caller already matched it to the prediction)."""
        dt = max(1e-3, t - self.t)
        pb, pr = self._predict(t)
        eb, er = bearing - pb, rng - pr
        self.bearing, self.range = pb + self.alpha * eb, pr + self.alpha * er
        if self.min_rate_dt <= dt < 1.0:
            self.bearing_rate += self.beta * eb / dt
            self.range_rate += self.beta * er / dt
            self._clamp_rates()
        self.t = t

    def _note_box(self, t, bearing, rng):
        """Remember boxes near the predicted target; two people there in one frame make it ambiguous."""
        pb, pr = self._predict(t)
        x, y = rng * math.cos(bearing), rng * math.sin(bearing)
        if math.hypot(x - pr * math.cos(pb), y - pr * math.sin(pb)) > self.ambiguity_radius:
            return
        self.boxes = [b for b in self.boxes if t - b[0] <= self.ambiguity_frame] + [(t, x, y)]
        for _, bx, by in self.boxes[:-1]:
            if math.hypot(x - bx, y - by) >= self.ambiguity_min_sep:
                self.ambiguous_until = t + self.ambiguity_window
                break

    def note_crowded(self, t):
        """Someone else is near the target (from the scan): keep the plain gate for ambiguity_window_s."""
        self.ambiguous_until = max(self.ambiguous_until, t + self.ambiguity_window)

    def accept(self, t, bearing, rng, chroma=None, hist=None):
        """True if this detection is the target; updates the track when it is."""
        if self.locked and t - self.t > self.unlock_after_s:
            self.reset()
        if self.locked:
            self._note_box(t, bearing, rng)
        if not self.locked:
            if self.lock_range[0] <= rng <= self.lock_range[1] and abs(bearing) <= self.lock_bearing:
                self.locked, self.t = True, t
                self.bearing, self.range = bearing, rng
                self.chroma = tuple(chroma) if chroma is not None else None
                self.hists = [hist] if hist is not None else []
                # the first second after lock-on keeps the plain gate: nobody else has been checked yet,
                # and a second box in this very frame must meet the lock-on box to count as ambiguous
                self.ambiguous_until = t + self.ambiguity_window
                self.boxes = [(t, rng * math.cos(bearing), rng * math.sin(bearing))]
                return True
            return False
        if self.cost(t, bearing, rng, chroma, hist) > self.gate:
            return self._reacquire(t, bearing, rng, chroma, hist)
        dt = max(1e-3, t - self.t)
        pb, pr = self._predict(t)
        eb, er = bearing - pb, rng - pr
        self.bearing, self.range = pb + self.alpha * eb, pr + self.alpha * er
        if dt >= 1.0:
            self.bearing_rate = self.range_rate = 0.0
        elif dt >= self.min_rate_dt:
            self.bearing_rate += self.beta * eb / dt
            self.range_rate += self.beta * er / dt
            self._clamp_rates()
        self.t = t
        self._learn_colour(chroma, hist)
        return True


# TargetGate settings exposed as ROS parameters, with TargetGate's own defaults
GATE_PARAMS = {
    'bearing_sigma_deg': 5.0,
    'lateral_sigma_m': 0.15,
    'ambiguity_window_s': 1.0,
    'ambiguity_radius_m': 1.0,
    'range_sigma_m': 0.15,
    'hist_weight': 0.25,
    'reacquire_after_s': 1.0,
    'reacquire_colour_max': 1.0,
    'reacquire_bearing_deg': 35.0,
    'reacquire_dist_m': 0.8,
    'reacquire_speed_mps': 1.5,
    'reacquire_dist_max_m': 3.0,
}


class SyncFusionNode(Node):
    def __init__(self):
        super().__init__('sync_fusion_node')

        # ---------- params ----------
        self.declare_parameter('max_dt', 0.10)
        self.declare_parameter('buffer_sec', 2.0)
        self.declare_parameter('yolo_topic', '/target_centroid_sector')
        self.declare_parameter('lidar_topic', '/lidar_sector_dists')
        self.declare_parameter('lidar_angles_topic', '/lidar_sector_angles')
        # Camera geometry, used to turn a centroid column into a bearing (Image/Camera.py: 70 deg, 640 px)
        self.declare_parameter('camera_hfov_deg', 70.0)
        self.declare_parameter('image_width', 640)
        # Target gate (Arena 3): publish only the person being followed
        self.declare_parameter('target_gate', True)
        self.declare_parameter('use_chroma', True)
        self.declare_parameter('use_hs_hist', True)  # torso hue-saturation histogram, when the camera sends it
        # Someone else in the corridor and nearer than the target sets the distance the controller sees
        self.declare_parameter('path_half_width_m', 0.7)
        self.declare_parameter('path_hold_s', 0.5)
        self.declare_parameter('path_margin_m', 0.4)  # treat them as this much nearer, so the robot gives way early
        # only someone at least this much nearer than the target is in the way; a spurious box over the
        # target itself reads the target's own LiDAR range and must not make the robot back off
        self.declare_parameter('path_min_gap_m', 0.2)
        # giving way stops the robot short of them; it never reads nearer than this (the controller's follow
        # distance), so the controller holds rather than reverses (pass_by s0/s1 on 5cfb21b backed off at 0.5-0.7
        # m/s from a worker 0.5 m away and fell 2.8 m behind). The LiDAR obstacle stop guards the corridor.
        self.declare_parameter('path_floor_m', 0.5)
        # LiDAR keeps the target when it leaves the camera's view (a side step, a sharp turn)
        self.declare_parameter('lidar_track', True)
        self.declare_parameter('scan_topic', '/scan')
        self.declare_parameter('lidar_angle_offset_deg', 180.0)  # as lidar_sectorizer_node.py angle_offset
        self.declare_parameter('lidar_angle_sign', 1.0)  # physical mount may reverse left/right
        self.declare_parameter('lidar_track_after_s', 0.3)  # camera silent this long -> use the LiDAR
        self.declare_parameter('lidar_track_max_s', 5.0)    # give up after this long without the camera
        self.declare_parameter('lidar_conflict_sep_deg', 20.0)
        self.declare_parameter('lidar_covered_motion_deadband_deg', 2.0)
        self.declare_parameter('lidar_assist_ref_max_s', 0.5)
        self.declare_parameter('lidar_out_of_view_max_s', 2.0)
        self.declare_parameter('lidar_out_of_view_hard_max_s', 3.5)
        self.declare_parameter('lidar_out_of_view_closing_deg', 3.0)
        self.declare_parameter('lidar_max_bearing_deg', 90.0)
        self.declare_parameter('lidar_conflict_behind_m', 1.5)
        self.declare_parameter('lidar_conflict_confirm_s', 0.5)
        self.declare_parameter('lidar_last_fix_guard', True)
        self.declare_parameter('lidar_edge_deg', 8.0)  # only when last seen this close to the image edge
        self.declare_parameter('lidar_scan_max_age_s', 0.3)  # older scans are never used to track
        # a box's range from the LiDAR cluster centred on it, not the nearest return in its sector
        self.declare_parameter('box_range_from_scan', True)
        # the scan tells the gate when someone else is near the target, whatever order the boxes come in
        self.declare_parameter('crowd_from_scan', True)
        self.declare_parameter('crowd_radius_m', 0.5)  # only returns this close to the predicted target count
        # each fresh scan moves the target track to the target's own cluster when nobody else is near it,
        # so a fast side step does not leave the camera gate behind (side_step twin failures)
        self.declare_parameter('lidar_assist', True)
        self.declare_parameter('lidar_assist_dist_m', 0.35)  # the cluster must be this close to the prediction
        # nobody walks faster than this: a cluster farther from the target's last fix is someone else
        # (a passer-by covering the target from the LiDAR, twin crossing run)
        self.declare_parameter('lidar_assist_speed_mps', 1.5)
        # the target's box where the gate predicts it, but the LiDAR range there is someone nearer covering it
        # (blind_corner: the bystander at the corner). Use the predicted range rather than the near one, which
        # made the follower stop as if the target were 0.5 m away; the obstacle stop in follow_stop deals with
        # whoever is in front. 0 turns it off.
        self.declare_parameter('occluded_gap_m', 0.4)
        self.declare_parameter('occluded_bearing_deg', 6.0)
        # the same value as follow_stop's obstacle_stop (the launch file passes one argument to both). The
        # occlusion range and the give-way floor leave the near person to the LiDAR stop; without that stop they
        # are turned off here, so the near range again holds the robot off them (T18 re-review, Codex
        # 2026-11-01 07:49, item 2)
        self.declare_parameter('obstacle_stop', True)
        # TargetGate tunables, so an experiment's -p really reaches the gate (undeclared -p are ignored)
        for name, value in GATE_PARAMS.items():
            self.declare_parameter(name, value)

        self.max_dt = float(self.get_parameter('max_dt').value)
        self.buffer_sec = float(self.get_parameter('buffer_sec').value)
        self.yolo_topic = str(self.get_parameter('yolo_topic').value)
        self.lidar_topic = str(self.get_parameter('lidar_topic').value)
        self.camera_hfov_deg = float(self.get_parameter('camera_hfov_deg').value)
        self.image_width = int(self.get_parameter('image_width').value)
        self.lidar_angles = []  # centre angle of each LiDAR sector, robot frame, left positive
        self.use_gate = bool(self.get_parameter('target_gate').value)
        self.use_chroma = bool(self.get_parameter('use_chroma').value)
        self.use_hs_hist = bool(self.get_parameter('use_hs_hist').value)
        gate_args = {name: float(self.get_parameter(name).value) for name in GATE_PARAMS}
        self.gate = TargetGate(**gate_args)
        self.path_half_width = float(self.get_parameter('path_half_width_m').value)
        self.path_hold = float(self.get_parameter('path_hold_s').value)
        self.path_margin = float(self.get_parameter('path_margin_m').value)
        self.path_min_gap = float(self.get_parameter('path_min_gap_m').value)
        self.path_floor = float(self.get_parameter('path_floor_m').value)
        self.path_block = None  # (time, range) of the latest other person in the corridor
        self.last_target = None  # (cx, cy, sector_id, range) last published for the target
        self.use_lidar_track = bool(self.get_parameter('lidar_track').value)
        self.lidar_offset = math.radians(float(self.get_parameter('lidar_angle_offset_deg').value))
        self.lidar_sign = float(self.get_parameter('lidar_angle_sign').value)
        if self.lidar_sign not in (-1.0, 1.0):
            raise ValueError('lidar_angle_sign must be -1.0 or 1.0')
        self.lidar_after = float(self.get_parameter('lidar_track_after_s').value)
        self.lidar_max = float(self.get_parameter('lidar_track_max_s').value)
        self.lidar_conflict_sep = math.radians(float(
            self.get_parameter('lidar_conflict_sep_deg').value))
        self.lidar_covered_motion_deadband = math.radians(float(
            self.get_parameter('lidar_covered_motion_deadband_deg').value))
        self.lidar_assist_ref_max = float(self.get_parameter('lidar_assist_ref_max_s').value)
        self.lidar_out_of_view_max = float(self.get_parameter('lidar_out_of_view_max_s').value)
        self.lidar_out_of_view_hard_max = float(self.get_parameter('lidar_out_of_view_hard_max_s').value)
        self.lidar_out_of_view_closing = math.radians(
            float(self.get_parameter('lidar_out_of_view_closing_deg').value))
        self.lidar_max_bearing = math.radians(float(self.get_parameter('lidar_max_bearing_deg').value))
        self.lidar_conflict_behind = float(self.get_parameter('lidar_conflict_behind_m').value)
        self.lidar_conflict_confirm = float(self.get_parameter('lidar_conflict_confirm_s').value)
        self.lidar_last_fix_guard = bool(self.get_parameter('lidar_last_fix_guard').value)
        if not math.isfinite(self.lidar_conflict_sep) or self.lidar_conflict_sep <= 0.0 \
                or self.lidar_conflict_sep >= math.radians(self.camera_hfov_deg):
            raise ValueError('lidar_conflict_sep_deg must be finite, > 0, and < camera_hfov_deg')
        if not math.isfinite(self.lidar_covered_motion_deadband) or self.lidar_covered_motion_deadband < 0.0 \
                or self.lidar_covered_motion_deadband >= self.lidar_conflict_sep:
            raise ValueError('lidar_covered_motion_deadband_deg must be finite, >= 0, and < lidar_conflict_sep_deg')
        for name, value in (('lidar_assist_ref_max_s', self.lidar_assist_ref_max),
                            ('lidar_out_of_view_max_s', self.lidar_out_of_view_max)):
            if not math.isfinite(value) or value <= 0.0:
                raise ValueError(f'{name} must be finite and > 0')
        if not math.isfinite(self.lidar_out_of_view_hard_max) \
                or self.lidar_out_of_view_hard_max < self.lidar_out_of_view_max:
            raise ValueError('lidar_out_of_view_hard_max_s must be finite and >= lidar_out_of_view_max_s')
        if not math.isfinite(self.lidar_out_of_view_closing) or self.lidar_out_of_view_closing <= 0.0:
            raise ValueError('lidar_out_of_view_closing_deg must be finite and > 0')
        if not math.isfinite(self.lidar_max_bearing) or self.lidar_max_bearing <= math.radians(self.camera_hfov_deg / 2.0) \
                or self.lidar_max_bearing > math.pi:
            raise ValueError('lidar_max_bearing_deg must be > camera_hfov_deg / 2 and <= 180')
        for name, value in (('lidar_conflict_behind_m', self.lidar_conflict_behind),
                            ('lidar_conflict_confirm_s', self.lidar_conflict_confirm)):
            if not math.isfinite(value) or value < 0.0:
                raise ValueError(f'{name} must be finite and >= 0')
        self.rejected_camera_boxes = []  # (time, bearing, range), since the last accepted camera fix
        self.scan_points = []     # latest scan as (robot-frame bearing, range)
        self.covered_fix = None   # the last camera fix after which someone nearer covered the target
        self.recent_ranges = []   # (time, range) of the camera fixes in the last second
        self.scan_time = None     # when it arrived
        self.scan_max_age = float(self.get_parameter('lidar_scan_max_age_s').value)
        self.box_range_from_scan = bool(self.get_parameter('box_range_from_scan').value)
        self.crowd_from_scan = bool(self.get_parameter('crowd_from_scan').value)
        self.crowd_radius = float(self.get_parameter('crowd_radius_m').value)
        self.crowd_logged = False  # last [CROWD] state written to the log
        self.lidar_assist = bool(self.get_parameter('lidar_assist').value)
        self.assist_dist = float(self.get_parameter('lidar_assist_dist_m').value)
        self.assist_scan_time = None  # the scan the last assist used, so each scan is used once
        self.assist_speed = float(self.get_parameter('lidar_assist_speed_mps').value)
        self.assist_last = None       # (time, bearing, range) of the last assist
        self.occl_gap = float(self.get_parameter('occluded_gap_m').value)
        if not bool(self.get_parameter('obstacle_stop').value):
            self.occl_gap, self.path_floor = 0.0, 0.0
            self.get_logger().info('[OBST] obstacle_stop off: occluded_gap_m and path_floor_m set to 0 '
                                   '(the near range is used, as before the LiDAR stop)')
        self.occl_bearing = math.radians(float(self.get_parameter('occluded_bearing_deg').value))
        self.occl_logged = False
        # the effective settings, so a run's log shows what it actually ran with
        self.get_logger().info('[GATE] ' + ' '.join(f'{k}={v:g}' for k, v in sorted(
            {**gate_args, 'crowd_from_scan': float(self.crowd_from_scan), 'crowd_radius_m': self.crowd_radius,
             'lidar_assist': float(self.lidar_assist), 'lidar_assist_dist_m': self.assist_dist,
             'lidar_assist_speed_mps': self.assist_speed, 'occluded_gap_m': self.occl_gap,
             'lidar_conflict_sep_deg': math.degrees(self.lidar_conflict_sep),
             'lidar_conflict_behind_m': self.lidar_conflict_behind,
             'lidar_conflict_confirm_s': self.lidar_conflict_confirm,
             'lidar_last_fix_guard': float(self.lidar_last_fix_guard)}.items())))
        self.last_camera_fix = None  # time of the last camera detection accepted as the target
        self.last_camera_bearing = 0.0
        self.prev_camera_bearing = None
        self.last_fix_guard_logged = set()
        self.cover_logged = set()
        self.covered_motion_logged = set()
        self.covered_speed_logged = set()
        self.out_of_view_logged = set()
        self.out_of_view_extended_logged = set()
        self.lidar_chain = []  # (scan_time, bearing, range) of published LiDAR-only fixes
        self.edge_exit_logged = set()
        self.far_box_logged = set()
        # Once an in-image box contradicts a LiDAR-only edge prediction, do not let LiDAR
        # keep commanding toward that edge. Resume only after the camera gate accepts a fix.
        self.camera_lidar_conflict = False
        self.edge_rad = math.radians(self.camera_hfov_deg / 2.0 - float(self.get_parameter('lidar_edge_deg').value))
        if not 0.0 < self.edge_rad < math.radians(self.camera_hfov_deg / 2.0):
            raise ValueError('lidar_edge_deg must be > 0 and < camera_hfov_deg / 2')

        # ---------- buffers ----------
        self.buf_yolo = deque()
        self.buf_lidar = deque()

        # ---------- QoS ----------
        qos_lidar = QoSProfile(
            reliability=QoSReliabilityPolicy.BEST_EFFORT,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=10,
            durability=QoSDurabilityPolicy.VOLATILE,
        )
        qos_yolo = 10

        # ---------- subs ----------
        self.sub_yolo = self.create_subscription(
            Int32MultiArray, self.yolo_topic, self.cb_yolo, qos_yolo)
        self.sub_lidar = self.create_subscription(
            Float32MultiArray, self.lidar_topic, self.cb_lidar, qos_lidar)
        self.sub_angles = self.create_subscription(
            Float32MultiArray, str(self.get_parameter('lidar_angles_topic').value), self.cb_angles, qos_lidar)
        self.sub_scan = self.create_subscription(
            LaserScan, str(self.get_parameter('scan_topic').value), self.cb_scan, qos_lidar)

        # ---------- pub ----------
        self.pub_synced = self.create_publisher(
            Float32MultiArray, '/synced_target', 10)

        # ---------- timers ----------
        self.gc_timer = self.create_timer(0.5, self.gc_buffers)
        self.track_timer = self.create_timer(LIDAR_TRACK_PERIOD_S, self.on_track_timer)
        self.sync_count = 0

        self.get_logger().info(
            f"SyncFusion started ✅ | yolo={self.yolo_topic} lidar={self.lidar_topic} "
            f"max_dt={self.max_dt:.3f}s buffer={self.buffer_sec:.1f}s"
        )

    def now_sec(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def gc_buffers(self):
        tnow = self.now_sec()
        while self.buf_yolo and (tnow - self.buf_yolo[0][0] > self.buffer_sec):
            self.buf_yolo.popleft()
        while self.buf_lidar and (tnow - self.buf_lidar[0][0] > self.buffer_sec):
            self.buf_lidar.popleft()

    def cb_yolo(self, msg):
        t = self.now_sec()
        if len(msg.data) < 3:
            return
        cx, cy, sector_id = msg.data[:3]
        # [cx, cy, sector, cb, cr, h0..h47] carries the clothing colour; old 3-value messages have none
        chroma = (msg.data[3], msg.data[4]) if len(msg.data) >= 5 and self.use_chroma else None
        hist = parse_hist(msg.data[5:]) if self.use_chroma and self.use_hs_hist else None
        self.buf_yolo.append((t, {'cx': cx, 'cy': cy, 'sector_id': sector_id}))
        self.try_sync_from_yolo(t, cx, cy, sector_id, chroma, hist)

    def cb_lidar(self, msg):
        t = self.now_sec()
        if not msg.data:
            return
        self.buf_lidar.append((t, list(msg.data)))

    def cb_scan(self, msg):
        pts = []
        for i, r in enumerate(msg.ranges):
            if math.isfinite(r) and msg.range_min < r < msg.range_max:
                a = (self.lidar_sign * (msg.angle_min + i * msg.angle_increment)
                     + self.lidar_offset + math.pi) % (2.0 * math.pi) - math.pi
                pts.append((a, r))
        self.scan_points = pts
        self.scan_time = self.now_sec()

    def on_track_timer(self):
        self.track_with_lidar(self.assist_with_lidar())

    def assist_with_lidar(self):
        """Move the target track to the target's own LiDAR cluster, once per fresh scan.

        The camera track lags a fast side step (0.25 m at 0.7 m is 20 deg in 0.3 s), so the next box falls
        outside the gate even though the LiDAR saw every step. Only a person-sized cluster within
        lidar_assist_dist_m of the prediction is taken, and only when the scan shows nobody else near the
        target (scan_crowded), so a passer-by is never taken this way; with someone close the camera
        decides alone, as before. Not more than lidar_track_max_s after the last camera fix.
        Returns (bearing, range) of the cluster used, or None.
        """
        if self.camera_lidar_conflict:
            return None  # let the gate time out; assisted scans must not prolong a conflicted track
        if not (self.use_gate and self.lidar_assist and self.gate.locked and self.last_camera_fix is not None):
            return None
        now = self.now_sec()
        if not scan_is_fresh(now, self.scan_time, self.scan_max_age) or self.scan_time == self.assist_scan_time:
            return None
        self.assist_scan_time = self.scan_time
        if now - self.last_camera_fix > self.lidar_max:
            return None
        if now < self.gate.ambiguous_until:
            # someone was just near the target (two boxes, or the scan's crowd check): their cluster may have
            # lent its range to the target's box, and following clusters would carry the track off with them
            # (twin crossing runs). Until the window ends the camera decides alone.
            return None
        pb, pr = self.gate._predict(now)
        found = lidar_track(self.scan_points, pb, pr, math.atan2(self.assist_dist, max(pr, 0.3)),
                            self.assist_dist, width_m=(0.05, 0.8))
        if found is None:
            return None
        bearing, rng = found
        if self._out_of_view_stop(bearing, now, rng):
            return None
        px, py = pr * math.cos(pb), pr * math.sin(pb)
        if math.hypot(rng * math.cos(bearing) - px, rng * math.sin(bearing) - py) > self.assist_dist:
            return None
        if scan_crowded(self.scan_points, bearing, rng, pb, pr, self.crowd_radius):
            return None
        if rng < pr - 0.2:
            return None  # well in front of where the target should be: someone covering it from the LiDAR
        conflict = self._rejected_box_conflicts(now, bearing, lidar_range=rng)
        if conflict:
            return None  # do not move the gate onto a cluster contradicted by the newest camera box
        # Assist is bounded by its reference age, the out-of-view limits, lidar_track_max_s, prediction,
        # and crowd checks. Assist never waives the edge-exit guard.
        # the last fix of the target, by the camera or by an earlier assist
        last = (self.last_camera_fix, self.last_camera_bearing, self.last_target[3]) \
            if self.last_target is not None else None
        if self.assist_last is not None and (last is None or self.assist_last[0] > last[0]):
            last = self.assist_last
        if last is not None:
            _, lb, lr = last
            moved = math.hypot(rng * math.cos(bearing) - lr * math.cos(lb), rng * math.sin(bearing) - lr * math.sin(lb))
            if moved > self.assist_speed * min(max(0.0, now - last[0]), self.lidar_assist_ref_max) + 0.08:
                return None  # faster than anyone walks: someone else, such as a passer-by covering the target
        self.gate.accept_lidar(now, bearing, rng)
        self.assist_last = (now, bearing, rng)
        return found

    def _out_of_view_stop(self, bearing, now, rng):
        if abs(bearing) <= math.radians(self.camera_hfov_deg / 2.0):
            return False
        age = now - self.last_camera_fix
        reason, detail = None, None
        if abs(bearing) > self.lidar_max_bearing:
            reason = 'bearing'
        elif age > self.lidar_out_of_view_hard_max:
            reason, detail = 'age', 'cap'
        elif age > self.lidar_out_of_view_max:
            reason = 'age'
            # Refusal returns before track_with_lidar appends; once this gap breaks the chain, it
            # cannot gather a 0.5 s closing history without publishing, so it stays stopped to camera fix.
            if not self.lidar_chain or self.scan_time - self.lidar_chain[-1][0] > LIDAR_CHAIN_MAX_GAP_S:
                detail = 'gap'
            elif bearing * self.lidar_chain[-1][1] <= 0.0:
                detail = 'side'
            else:
                dt = max(0.0, self.scan_time - self.lidar_chain[-1][0])
                moved = math.hypot(rng * math.cos(bearing) - self.lidar_chain[-1][2] * math.cos(self.lidar_chain[-1][1]),
                                   rng * math.sin(bearing) - self.lidar_chain[-1][2] * math.sin(self.lidar_chain[-1][1]))
                if moved > self.assist_speed * dt + 0.08:
                    detail = 'jump'
                else:
                    history = next((entry for entry in reversed(self.lidar_chain)
                                    if self.scan_time - entry[0] >= LIDAR_CLOSING_WINDOW_S), None)
                    if history is None or abs(bearing) > abs(history[1]) - self.lidar_out_of_view_closing:
                        detail = 'not-closing'
                    else:
                        # "closing" is in the robot's frame: the robot's own turn closes anything that stands
                        # still too, so this says the camera will soon see it, not whose cluster it is
                        if self.last_camera_fix not in self.out_of_view_extended_logged:
                            self.get_logger().info(f'[LIDAR] extended follow bearing={math.degrees(bearing):.1f}deg '
                                                   f'age={age:.2f}s')
                            self.out_of_view_extended_logged.add(self.last_camera_fix)
                        return False
        if reason is None:
            return False
        key = (self.last_camera_fix, reason)
        if key not in self.out_of_view_logged:
            self.get_logger().info(f'[LIDAR] out-of-view stop bearing={math.degrees(bearing):.1f}deg '
                                   f'age={age:.2f}s reason={reason}' +
                                   (f' detail={detail}' if reason == 'age' and detail else ''))
            self.out_of_view_logged.add(key)
        return True

    def track_with_lidar(self, assisted=None):
        """The target stepped out of the camera's view: keep it with the LiDAR and turn towards it.

        Only when it was last seen near the image edge. If it vanished from the middle of the image
        the camera or detector failed instead, and the controller's normal stop applies.
        """
        if not (self.use_gate and self.use_lidar_track and self.gate.locked and self.last_target is not None):
            return
        if self.camera_lidar_conflict:
            return  # fail closed until identity is confirmed again by an accepted camera box
        now = self.now_sec()
        if self.last_camera_fix is None or now - self.last_camera_fix < self.lidar_after \
                or now - self.last_camera_fix > self.lidar_max:
            return
        pb, pr = self.gate._predict(now)
        if not scan_is_fresh(now, self.scan_time, self.scan_max_age):
            return  # no recent scan: do not steer by an old one; the controller's normal stop applies
        # last seen near the edge, or moving fast enough to be past it by now (frames arrive late), or
        # covered by someone nearer at the last bearing it was seen (blind_corner: it walked behind the
        # bystander, out of the image on the far side, and only the LiDAR could see it come out)
        if abs(self.last_camera_bearing) < self.edge_rad and abs(pb) < self.edge_rad \
                and self.covered_fix != self.last_camera_fix:
            cover = box_range(self.scan_points, self.last_camera_bearing)
            if cover is None or cover >= pr - max(self.occl_gap, 0.2):
                return
            # remembered until the next camera fix: once the target has come out beyond the one who covered
            # it, they no longer cover the bearing it was last seen at (blind_corner s3 on a30c90d)
            self.covered_fix = self.last_camera_fix
            if self.covered_fix not in self.cover_logged:
                self.get_logger().info(f'[COVER] on fix={self.covered_fix:.3f} cover={cover:.2f} '
                                       f'pr={pr:.2f} seen={max([r0 for _, r0 in self.recent_ranges] + [self.last_target[3]]):.2f}')
                self.cover_logged.add(self.covered_fix)
        if assisted is not None:
            bearing, rng = assisted  # the assist already moved the track to the target's own cluster
        else:
            # only returns no nearer than the target should be: someone the target walked behind is not it
            # (blind_corner s4 on bddf0ba took the bystander and the gate followed them for 4 s)
            # nor nearer than it was last seen by the camera: fix by fix the track can creep onto the edge of
            # someone it walked past (blind_corner s0 on f01dd98 ended on the bystander at 0.28 m)
            # the farthest of the last second's camera ranges: as the target goes behind someone its box range
            # drops to theirs (0.50 m for a target 0.78 m out, blind_corner s0 on 47109fb, which then took them)
            seen = max([r0 for _, r0 in self.recent_ranges] + [self.last_target[3]])
            far = [p for p in self.scan_points if p[1] >= max(pr, seen) - 0.2]
            covered = self.covered_fix == self.last_camera_fix
            motion = None
            if covered and self.prev_camera_bearing is not None:
                delta = self.last_camera_bearing - self.prev_camera_bearing
                if abs(delta) >= self.lidar_covered_motion_deadband:
                    motion = 1 if delta > 0.0 else -1
            window = math.radians(40.0 if covered else 25.0)
            tol = min(1.2, 0.5 + 1.0 * max(0.0, now - self.gate.t - 0.5))
            unfiltered = lidar_track(far, pb, pr, window, tol)
            if covered:
                # With unknown motion, including a single recent camera fix, retain only clusters within
                # the separation of the last camera bearing. Known motion also allows its forward side.
                far = [p for p in far if abs(p[0] - self.last_camera_bearing) <= self.lidar_conflict_sep
                       or (motion is not None and (p[0] - self.last_camera_bearing) * motion > 0.0)]
            # out from behind someone, it can be anywhere past them: a wider window than at the image edge
            # the prediction holds still after a second unseen while the target walks on: allow walking pace
            # in range for the time it has been unseen (blind_corner s2 on 1b5dc92 lost it 1.3 m out at 0.5 m)
            found = lidar_track(far, pb, pr, window, tol)
            if covered and (found is None or unfiltered is not None and
                            abs(found[0] - unfiltered[0]) > 1e-6):
                if unfiltered is not None:
                    side = 1 if unfiltered[0] > self.last_camera_bearing else -1
                    log_key = (self.last_camera_fix, side)
                    if log_key not in self.covered_motion_logged:
                        motion_text = 'known' if motion is not None else 'unknown'
                        prev_text = 'none' if self.prev_camera_bearing is None else \
                            f'{math.degrees(self.prev_camera_bearing):.1f}deg'
                        self.get_logger().info(f'[CONFLICT] covered-motion cluster={math.degrees(unfiltered[0]):.1f}deg '
                                               f'fix={math.degrees(self.last_camera_bearing):.1f}deg '
                                               f'prev={prev_text} motion={motion_text}')
                        self.covered_motion_logged.add(log_key)
            if found is None:
                return
            bearing, rng = found
        conflict = self._rejected_box_conflicts(now, bearing, lidar_range=rng)
        if conflict:
            box_b, box_r, age, d, newest = conflict
            self._set_camera_lidar_conflict(True, 'memory-track', box_b, box_r, bearing,
                                            age=age, distance=d, newest=newest)
            return
        if self._out_of_view_stop(bearing, now, rng):
            return
        # after the memory check, so a contradicted track still latches memory-track; this only refuses
        # a jump away from the latest fix that no remembered box contradicts (P4: four missed frames)
        if assisted is None and self.lidar_last_fix_guard:
            fix = (self.last_camera_fix, self.last_camera_bearing, 'camera')
            if self.assist_last is not None and self.assist_last[0] > fix[0]:
                fix = (self.assist_last[0], self.assist_last[1], 'assist')
            fix_time, fix_bearing, fix_source = fix
            edge_exit = (fix_source == 'camera' and abs(fix_bearing) >= self.edge_rad and bearing * fix_bearing > 0 and
                         abs(bearing) >= abs(fix_bearing))
            # An outward exit from the edge band is the target leaving the image; T22 starts inside it.
            if abs(bearing - fix_bearing) > self.lidar_conflict_sep and not edge_exit \
                    and self.covered_fix != self.last_camera_fix:
                side = 1 if bearing > fix_bearing else -1
                log_key = (fix_time, side)
                if log_key not in self.last_fix_guard_logged:
                    self.get_logger().info(f'[CONFLICT] last-fix cluster={math.degrees(bearing):.1f}deg '
                                           f'fix={math.degrees(fix_bearing):.1f}deg age={now - fix_time:.3f}s '
                                           f'source={fix_source}')
                    self.last_fix_guard_logged.add(log_key)
                return
            if edge_exit and self.covered_fix != self.last_camera_fix \
                    and abs(bearing - fix_bearing) > self.lidar_conflict_sep \
                    and fix_time not in self.edge_exit_logged:
                self.get_logger().info(f'[CONFLICT] edge-exit allowed cluster={math.degrees(bearing):.1f}deg '
                                       f'fix={math.degrees(fix_bearing):.1f}deg')
                self.edge_exit_logged.add(fix_time)
        if assisted is None and self.covered_fix == self.last_camera_fix:
            moved = math.hypot(rng * math.cos(bearing) - seen * math.cos(self.last_camera_bearing),
                               rng * math.sin(bearing) - seen * math.sin(self.last_camera_bearing))
            limit = self.assist_speed * max(0.0, now - self.last_camera_fix) + 0.15
            if moved > limit:
                side = 1 if bearing > self.last_camera_bearing else -1
                log_key = (self.last_camera_fix, side)
                if log_key not in self.covered_speed_logged:
                    self.get_logger().info(f'[CONFLICT] covered-speed cluster={math.degrees(bearing):.1f}deg '
                                           f'fix={self.last_camera_fix:.3f} moved={moved:.2f}m limit={limit:.2f}m')
                    self.covered_speed_logged.add(log_key)
                return
        if assisted is None:
            self.gate.accept_lidar(now, bearing, rng)
        # the image edge on the target's side: the controller turns that way at its full turn rate. A target
        # covered inside the image (blind_corner) is given at its own column instead: sent to the edge at 6 deg,
        # the robot spun at full rate past it and out of view (s1 on e80a83d)
        if abs(bearing) < math.radians(self.camera_hfov_deg / 2.0 - 3.0):
            cx = bearing_to_cx(bearing, self.image_width, self.camera_hfov_deg)
            sector = min(8, int(cx * 9 / self.image_width))
        else:
            cx = 0 if bearing > 0 else self.image_width - 1
            sector = 0 if bearing > 0 else 8
        _, cy, _, _ = self.last_target
        if self.scan_time is not None and (not self.lidar_chain or self.scan_time > self.lidar_chain[-1][0]):
            entry = (self.scan_time, bearing, rng)
            if self.lidar_chain and self.scan_time - self.lidar_chain[-1][0] > LIDAR_CHAIN_MAX_GAP_S:
                self.lidar_chain = []
            self.lidar_chain.append(entry)
            self.lidar_chain = [item for item in self.lidar_chain
                                if self.scan_time - item[0] <= 1.0]
        self.publish_synced(cx, cy, rng, sector, 0.0)

    def _being_followed(self, t):
        """Whether the target is being followed: a recent published LiDAR-only fix, or a camera fix so recent that
        the LiDAR has not had its first turn yet (lidar_track_after_s, then up to one timer period)."""
        if self.lidar_chain and t - self.lidar_chain[-1][0] <= LIDAR_CHAIN_MAX_GAP_S:
            return True
        return t - self.last_camera_fix <= self.lidar_after + LIDAR_TRACK_PERIOD_S

    def _rejected_box_confirmed(self, t_box, box_bearing):
        """Whether another frame's rejected box, close in time and bearing, backs up a box whose range is unusable."""
        return any(other_t != t_box and abs(other_t - t_box) <= self.lidar_conflict_confirm
                   and abs(other_b - box_bearing) <= self.lidar_conflict_sep
                   for other_t, other_b, _ in self.rejected_camera_boxes)

    def _rejected_box_conflicts(self, now, lidar_bearing, exclude_time=None, lidar_range=None,
                                exclude_bearing=None):
        """Whether a recent rejected in-image box contradicts this LiDAR bearing."""
        if self.last_camera_fix is None:
            return False
        if lidar_range is None and self.last_target is not None:
            lidar_range = self.last_target[3]
        half_fov = math.radians(self.camera_hfov_deg / 2.0)
        # drop only expired entries; exclude_time skips the box being handled without forgetting it
        self.rejected_camera_boxes = [entry for entry in self.rejected_camera_boxes
                                      if entry[0] >= self.last_camera_fix
                                      and now - entry[0] <= self.lidar_max]
        entries = [entry for entry in self.rejected_camera_boxes
                   if not (entry[0] == exclude_time and
                           (exclude_bearing is None or entry[1] == exclude_bearing))]
        usable = []
        for t_box, box_bearing, box_range in entries:
            if abs(box_bearing) >= half_fov or abs(box_bearing - lidar_bearing) <= self.lidar_conflict_sep:
                continue
            if not math.isfinite(box_range) and not self._rejected_box_confirmed(t_box, box_bearing):
                continue
            usable.append((t_box, box_bearing, box_range))
        if not usable:
            return None
        t_box, box_bearing, box_range = max(usable, key=lambda entry: entry[0])
        age = now - t_box
        if lidar_range is None or not math.isfinite(lidar_range):
            return box_bearing, box_range, age, 0.0, True
        ranges = [lidar_range]
        if math.isfinite(box_range) and box_range <= lidar_range + self.lidar_conflict_behind:
            ranges.append(box_range)
        d = min(math.hypot(r * math.cos(box_bearing) - lidar_range * math.cos(lidar_bearing),
                           r * math.sin(box_bearing) - lidar_range * math.sin(lidar_bearing))
                for r in ranges)
        return box_bearing, box_range, age, d, True

    def _set_camera_lidar_conflict(self, active, reason=None, box_bearing=None, box_range=None,
                                   lidar_bearing=None, age=None, distance=None, newest=None):
        if bool(active) == self.camera_lidar_conflict:
            return
        self.camera_lidar_conflict = bool(active)
        if active:
            details = f' age={age:.3f}s d={distance:.3f}m newest={int(bool(newest))}' \
                if age is not None else ''
            self.get_logger().info(f'[CONFLICT] on reason={reason} box_bearing={math.degrees(box_bearing):.1f}deg '
                                   f'box_range={box_range:.2f}m lidar_bearing={math.degrees(lidar_bearing):.1f}deg'
                                   + details)
        else:
            self.get_logger().info('[CONFLICT] off reason=camera-accepted')

    def cb_angles(self, msg):
        self.lidar_angles = list(msg.data)

    def publish_synced(self, cx, cy, dist, sector_id, best_dt):
        stamp = self.get_clock().now().nanoseconds * 1e-9
        out = Float32MultiArray()
        out.data = [float(cx), float(cy), float(dist), float(sector_id), float(best_dt * 1000.0), float(stamp)]
        self.pub_synced.publish(out)

    def try_sync_from_yolo(self, ty, cx, cy, sector_id, chroma=None, hist=None):
        if not self.buf_lidar or not self.lidar_angles:
            return

        best = None
        best_dt = 1e9
        for tl, data in self.buf_lidar:
            dt = abs(tl - ty)
            if dt < best_dt:
                best_dt = dt
                best = (tl, data)

        if best is None or best_dt > self.max_dt:
            return

        tl, lidar_data = best
        # Match by direction, not by index: camera sectors split the image left to right,
        # LiDAR sectors split an angle range in the other order and over a different width.
        bearing = camera_bearing_rad(cx, self.image_width, self.camera_hfov_deg)
        lidar_sector = nearest_sector(bearing, self.lidar_angles[:len(lidar_data)])
        dist = float('inf')
        if lidar_sector is not None:
            dist = lidar_data[lidar_sector]
        if self.box_range_from_scan and scan_is_fresh(ty, self.scan_time, self.scan_max_age):
            own = box_range(self.scan_points, bearing)
            dist = own if own is not None else float('inf')

        live_track = (self.use_gate and self.gate.locked and self.gate.t is not None
                      and self.last_camera_fix is not None
                      and 0.0 <= ty - self.last_camera_fix <= self.lidar_max
                      and abs(bearing) < math.radians(self.camera_hfov_deg / 2.0))
        if live_track and not math.isfinite(dist):
            self.rejected_camera_boxes.append((ty, bearing, dist))

        # ✅ skip inf distance
        if not math.isfinite(dist):
            self.get_logger().debug(f"Skip frame: invalid LiDAR dist in sector {sector_id}")
            return

        reason = 'gate'
        if self.use_gate and self.crowd_from_scan and self.gate.locked:
            if not scan_is_fresh(ty, self.scan_time, self.scan_max_age):
                # no fresh scan (stale, missing or dated ahead): nobody can be ruled out beside the
                # target, so keep the plain gate rather than let a stranger in (T15, Codex)
                self.gate.note_crowded(ty)
                reason = 'no-fresh-scan'
            else:
                pb, pr = self.gate._predict(ty)
                if scan_crowded(self.scan_points, bearing, dist, pb, pr, self.crowd_radius):
                    self.gate.note_crowded(ty)
                    reason = 'scan'
        if self.use_gate:
            # one line each time the plain gate starts or stops being forced, for robot day (E4b)
            crowded = self.gate.locked and ty < self.gate.ambiguous_until
            if crowded != self.crowd_logged:
                self.get_logger().info(f"[CROWD] {'on' if crowded else 'off'} t={ty:.2f}"
                                       + (f" reason={reason}" if crowded else ''))
                self.crowd_logged = crowded

        occluded = False
        if self.use_gate and self.gate.locked and self.occl_gap > 0.0:
            pb, pr = self.gate._predict(ty)
            occluded = abs(bearing - pb) <= self.occl_bearing and dist < pr - self.occl_gap
            if occluded:
                dist = pr  # the target's own range, as predicted; someone nearer covers it from the LiDAR
            if occluded != self.occl_logged:
                self.get_logger().info(f"[OCCL] {'on' if occluded else 'off'} t={ty:.2f}"
                                       + (f" predicted range {pr:.2f} m" if occluded else ''))
                self.occl_logged = occluded
        if self.use_gate and not self.gate.accept(ty, bearing, dist, chroma, hist):
            # only against a live track: after an unlock gate.t is None and _predict would raise (T22 round 3)
            remembered = False
            if self.gate.locked and self.gate.t is not None and self.last_camera_fix is not None \
                    and ty - self.last_camera_fix <= self.lidar_max and math.isfinite(dist):
                pb, pr = self.gate._predict(ty)
                remembered_range = dist if dist <= pr + self.lidar_conflict_behind else math.inf
                self.rejected_camera_boxes.append((ty, bearing, remembered_range))
                remembered = True
            if self.gate.locked and self.gate.t is not None:
                pb, pr = self.gate._predict(ty)
                if camera_lidar_conflict(bearing, pb, self.edge_rad,
                                         math.radians(self.camera_hfov_deg / 2.0)):
                    # A box far behind the track is either the target with the LiDAR looking past them, which
                    # comes again in the next frames, or a single false detection (blind_corner s2 on 4e17875:
                    # 7.1 m, the robot stopped on the real target). So it needs the second box the memory check
                    # asks for. A box that could not be remembered can never be confirmed: latch at once.
                    # It may wait only while the target is being followed. After a gap the prediction has run on
                    # alone, and the LiDAR can come back on something else (side_step s2 on 10e49a0: a bush 0.9 m
                    # behind the target, and the robot turned past the target): latch at once, as before.
                    if dist <= pr + self.lidar_conflict_behind or not remembered \
                            or not self._being_followed(ty) \
                            or self._rejected_box_confirmed(ty, bearing):
                        self._set_camera_lidar_conflict(True, 'edge', bearing, dist, pb)
                    elif not self.camera_lidar_conflict and self.last_camera_fix not in self.far_box_logged:
                        self.get_logger().info(f'[CONFLICT] far-box waiting box_bearing={math.degrees(bearing):.1f}deg '
                                               f'box_range={dist:.2f}m predicted_range={pr:.2f}m '
                                               f'camera_fix={ty - self.last_camera_fix:.2f}s ago')
                        self.far_box_logged.add(self.last_camera_fix)
            # another person, not the one being followed: remember them only if they are in the way
            # Only someone in the corridor and clearly nearer than the target is in the way
            if self.last_target is not None and in_path(bearing, dist, self.path_half_width) \
                    and dist < self.last_target[3] - self.path_min_gap:
                self.path_block = (ty, dist)  # kept while latched, for the first fix after it clears
                target_bearing = camera_bearing_rad(self.last_target[0], self.image_width,
                                                    self.camera_hfov_deg)
                conflict = self._rejected_box_conflicts(ty, target_bearing, exclude_time=ty,
                                                        lidar_range=self.last_target[3],
                                                        exclude_bearing=bearing)
                if conflict:
                    box_b, box_r, age, d, newest = conflict
                    self._set_camera_lidar_conflict(True, 'memory-track', box_b, box_r, target_bearing,
                                                    age=age, distance=d, newest=newest)
                if not self.camera_lidar_conflict:
                    # They may hide the target, so give way now instead of waiting to see the target again
                    cx_t, cy_t, sector_t, _ = self.last_target
                    self.publish_synced(cx_t, cy_t, max(self.path_floor, dist - self.path_margin), sector_t, best_dt)
            return  # while latched nothing is published from any path: the controller stops
        self.last_target = (cx, cy, sector_id, dist)  # the target's own range, before any give-way
        self.recent_ranges = [(t0, r0) for t0, r0 in self.recent_ranges if ty - t0 <= 1.0] + [(ty, dist)]
        old_fix, old_bearing = self.last_camera_fix, self.last_camera_bearing
        self.prev_camera_bearing = old_bearing if old_fix is not None and ty - old_fix <= 1.0 else None
        self.last_camera_fix = ty
        self.lidar_chain.clear()
        self.last_camera_bearing = bearing
        self.rejected_camera_boxes.clear()
        self._set_camera_lidar_conflict(False)
        if self.path_block is not None and ty - self.path_block[0] <= self.path_hold:
            dist = min(dist, max(self.path_floor, self.path_block[1] - self.path_margin))  # give way to whoever is in it
        self.publish_synced(cx, cy, dist, sector_id, best_dt)

        self.sync_count += 1
        if self.sync_count % 10 == 0:
            self.get_logger().info(
                f"[SYNC] cx={cx:.1f}, cy={cy:.1f}, dist={dist:.2f}m, sector={sector_id}, dt={best_dt * 1000.0:.1f}ms"
            )


def main():
    rclpy.init()
    node = SyncFusionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()

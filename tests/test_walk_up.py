"""A stranger who steps out beside the target, through the node's own path (try_sync_from_yolo).

Integration's T15 finding: the wider lateral gate is used while the target looks alone, and "alone" was
only known from two boxes in one frame. A stranger whose box comes first in that frame, or whose box
comes in a frame where the target's is missed, was taken as the target.
"""

import math
import types
import unittest

from test_target_gate import _load
import test_sector_association

person = test_sector_association.SectorAssociationTest._person


def scan(*objects):
    """One return per ray, the nearest, as a LiDAR sees several objects."""
    best = {}
    for pts in objects:
        for b, r in pts:
            best[round(b, 6)] = min(best.get(round(b, 6), math.inf), r)
    return sorted(best.items())


class FakeNode:
    def __init__(self, name):
        self.parameters = {}
        self.published = []

    def declare_parameter(self, name, default):
        self.parameters[name] = self.overrides.get(name, default)

    def get_parameter(self, name):
        return types.SimpleNamespace(value=self.parameters[name])

    def create_subscription(self, *args):
        pass

    create_timer = create_subscription

    def create_publisher(self, *args):
        return types.SimpleNamespace(publish=lambda msg: self.published.append(list(msg.data)))

    def get_logger(self):
        self.logs = getattr(self, 'logs', [])
        return types.SimpleNamespace(info=self.logs.append, debug=lambda *a: None)

    def get_clock(self):
        return types.SimpleNamespace(now=lambda: types.SimpleNamespace(nanoseconds=0))


class Msg:
    def __init__(self):
        self.data = []


def make_node(**overrides):
    FakeNode.overrides = overrides
    m = _load(node_class=FakeNode)
    m.QoSProfile = lambda **kwargs: None
    m.QoSReliabilityPolicy = types.SimpleNamespace(BEST_EFFORT=1)
    m.QoSHistoryPolicy = types.SimpleNamespace(KEEP_LAST=1)
    m.QoSDurabilityPolicy = types.SimpleNamespace(VOLATILE=1)
    m.Float32MultiArray = Msg
    node = m.SyncFusionNode()
    node.lidar_angles = [0.0]
    return m, node


class WalkUpTest(unittest.TestCase):
    W, HFOV = 640, 70.0

    def _out_of_view_steps(self, bearing_for_age, hard_max=3.5, assist=False, **overrides):
        _, node = make_node(lidar_assist=assist, lidar_last_fix_guard=False,
                            lidar_out_of_view_hard_max_s=hard_max, **overrides)
        node.gate.accept(0.0, math.radians(3.0), 0.95)
        node.gate.accept(1.2, math.radians(3.0), 0.95)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(3.0), 0.95, 1.2
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.last_target = (320, 240, 4, 0.95)
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        # An accepted image fix establishes the reference; later evidence is built only by track_with_lidar.
        b = math.radians(3.0)
        node.scan_points = scan(person(1.15 * math.cos(b), 1.15 * math.sin(b)))
        node.scan_time = 1.3
        node.buf_lidar.append((1.3, [0.95]))
        node.try_sync_from_yolo(1.3, int(round(self.W / 2.0 - f * math.tan(b))), 240, 4)
        self.assertEqual(node.last_camera_fix, 1.3)
        node.published.clear()

        def step(age):
            bearing_deg = bearing_for_age(age)
            bearing = math.radians(bearing_deg)
            t = node.last_camera_fix + age
            # Keep the predictor near the real return so each tick tests the out-of-view gate.
            node.gate.bearing, node.gate.range, node.gate.t = bearing, 0.95, t
            node.gate.bearing_rate = node.gate.range_rate = 0.0
            node.scan_points = [(math.radians(bearing_deg + k), 0.85) for k in range(-6, 7)]
            node.scan_time = t
            node.now_sec = lambda t=t: t
            before = len(node.published)
            node.on_track_timer()
            return len(node.published) > before

        return node, step

    def _step_out_of_view_ticks(self, step, through, skipped=()):
        # returns the ages that published
        ages = [k / 10.0 for k in range(1, int(round(through * 10)) + 1) if k / 10.0 not in skipped]
        return [age for age in ages if step(age)]

    def test_remembered_opposite_boxes_block_edge_track_and_clear_on_camera_fix(self):
        _, node = make_node()
        node.gate.accept(0.0, 0.0, 0.95)
        node.gate.accept(1.2, 0.0, 0.95)
        node.gate.bearing = math.radians(3.0)
        node.gate.range = 0.95
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.gate.t = 1.2
        node.last_target = (320, 240, 4, 0.95)
        node.recent_ranges = [(1.2, 0.95)]
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)

        def camera(t, deg, rng):
            b = math.radians(deg)
            node.scan_points = scan(person(rng * math.cos(b), rng * math.sin(b)))
            node.scan_time = t
            node.buf_lidar.clear()
            node.buf_lidar.append((t, [rng]))
            cx = int(round(self.W / 2.0 - f * math.tan(b)))
            node.try_sync_from_yolo(t, cx, 240, 4)

        camera(1.3, 3.0, 0.95)
        self.assertEqual(node.last_camera_fix, 1.3)
        # As on the robot (E6 bag, [CROWD] on): someone was just beside the target, so the plain gate applies
        # and the boxes of the person stepping right are rejected; it ends before the LiDAR track call.
        node.gate.ambiguous_until = 1.75
        # Rejected boxes are all recorded while the prediction remains within the edge threshold.
        for offset, deg in ((0.0, -6.9), (0.165, -17.3), (0.367, -26.6), (0.521, -30.5)):
            t = 1.3 + offset
            node.gate.bearing = math.radians(20.0)
            node.gate.t = t
            self.assertLess(abs(node.gate._predict(t)[0]), node.edge_rad)
            camera(t, deg, 0.9)
            self.assertEqual(node.last_camera_fix, 1.3)
            self.assertFalse(node.camera_lidar_conflict)  # the round-3 latch alone misses this sequence
        self.assertEqual(len(node.rejected_camera_boxes), 4)
        node.gate.bearing = math.radians(31.0)
        node.gate.t = 1.3 + 0.739
        now = 1.3 + 0.739
        node.now_sec = lambda: now
        node.scan_points = [(math.radians(b), 0.92) for b in range(21, 36)]  # one 0.24 m cluster near +28 deg
        node.scan_time = now
        predicted, pr = node.gate._predict(now)
        self.assertGreaterEqual(abs(predicted), node.edge_rad)
        self.assertTrue(node.scan_time is not None and abs(now - node.scan_time) <= node.scan_max_age)
        self.assertTrue(any(abs(b - predicted) < math.radians(25) and abs(r - pr) <= 0.5
                            for b, r, _ in _load().lidar_clusters(node.scan_points)))
        before = len(node.published)
        node.track_with_lidar()
        self.assertTrue(node.camera_lidar_conflict)
        self.assertEqual(len(node.published), before)  # nothing from the LiDAR track

        # A camera-accepted fix clears both the latch and remembered boxes; the next edge track resumes.
        node.gate.bearing = math.radians(3.0)
        node.gate.t = 2.0
        camera(2.0, 3.0, 0.95)
        self.assertFalse(node.camera_lidar_conflict)
        self.assertEqual(node.rejected_camera_boxes, [])
        node.gate.bearing = math.radians(31.0)
        node.gate.t = 2.0
        node.now_sec = lambda: 2.4
        node.scan_points = [(math.radians(b), 0.95) for b in range(42, 56)]  # the left cluster again
        node.scan_time = 2.4
        before = len(node.published)
        node.track_with_lidar()
        self.assertEqual(len(node.published), before)  # +49 deg is 46 deg from the +3 deg fix: last-fix guard
        self.assertFalse(node.camera_lidar_conflict)  # refused without a latch
        # precondition for the memory rule: the jump from the last camera fix is over lidar_conflict_sep_deg, so
        # the round-10 last-fix guard would refuse it; that guard is tested on its own
        node.lidar_last_fix_guard = False
        node.track_with_lidar()
        self.assertEqual(len(node.published), before + 1)
        self.assertEqual(node.published[-1][0], 0.0)

    def test_rejected_opposite_box_farther_than_behind_limit_does_not_block_edge_track(self):
        _, node = make_node()
        node.gate.accept(0.0, 0.0, 0.9)
        node.gate.accept(1.2, 0.0, 0.9)
        node.gate.bearing = math.radians(3.0)
        node.gate.range = 0.9
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.gate.t = 1.2
        node.last_target = (320, 240, 4, 0.9)
        node.last_camera_fix = 1.2
        node.last_camera_bearing = math.radians(3.0)
        node.recent_ranges = [(1.2, 0.9)]
        b = math.radians(-20.0)
        node.scan_points = scan(person(3.0 * math.cos(b), 3.0 * math.sin(b)))
        node.scan_time = 1.3
        node.buf_lidar.clear()
        node.buf_lidar.append((1.3, [3.0]))
        cx = int(round(self.W / 2.0 - (self.W / 2.0 / math.tan(math.radians(self.HFOV) / 2.0))
                       * math.tan(b)))
        node.gate.ambiguous_until = 1.35  # plain gate for this frame, as in the bag
        node.try_sync_from_yolo(1.3, cx, 240, 4)
        self.assertEqual(node.last_camera_fix, 1.2)  # rejected
        self.assertGreater(3.0, node.gate._predict(1.3)[1] + node.lidar_conflict_behind)
        # clearly behind the target: remembered without a range (round 8), and alone it needs confirmation
        self.assertEqual([r for _, _, r in node.rejected_camera_boxes], [math.inf])
        node.gate.bearing = math.radians(31.0)
        node.gate.range = 0.9
        node.gate.t = 1.4
        node.now_sec = lambda: 1.8
        node.scan_points = [(math.radians(deg), 0.9) for deg in range(42, 56)]
        node.scan_time = 1.8
        predicted, pr = node.gate._predict(1.8)
        self.assertGreaterEqual(abs(predicted), node.edge_rad)
        self.assertLessEqual(abs(1.8 - node.scan_time), node.scan_max_age)
        self.assertIsNotNone(_load().lidar_track(node.scan_points, predicted, pr, math.radians(25), 0.5))
        # precondition for the memory rule: the jump from the last camera fix is over lidar_conflict_sep_deg, so
        # the round-10 last-fix guard would refuse it; that guard is tested on its own
        node.lidar_last_fix_guard = False
        node.track_with_lidar()
        self.assertFalse(node.camera_lidar_conflict)
        self.assertTrue(node.published)
        self.assertEqual(node.published[-1][0], 0.0)

    def test_remembered_box_uses_angular_separation_for_edge_track(self):
        _, node = make_node()
        node.gate.accept(0.0, 0.0, 0.95)
        node.gate.accept(1.2, 0.0, 0.95)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(3), 0.95, 1.2
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.last_target = (320, 240, 4, 0.95)
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(-30)
        node.recent_ranges = [(1.2, 0.95)]
        node.gate.ambiguous_until = 2.0
        # Rejected box at -15 deg; the first edge candidate (-28 deg) is 13 deg away, within the 20 deg separation.
        box_bearing = math.radians(-15)
        node.gate.bearing, node.gate.t = math.radians(-40), 1.3  # far enough from the box for the gate to reject it
        node.scan_points = scan(person(0.95 * math.cos(box_bearing), 0.95 * math.sin(box_bearing)))
        node.scan_time = 1.3
        node.buf_lidar.append((1.3, [0.95]))
        cx = int(round(self.W / 2.0 - (self.W / 2.0 / math.tan(math.radians(self.HFOV) / 2.0))
                       * math.tan(box_bearing)))
        node.try_sync_from_yolo(1.3, cx, 240, 4)
        self.assertEqual(node.last_camera_fix, 1.2)
        self.assertEqual(len(node.rejected_camera_boxes), 1)
        self.assertAlmostEqual(math.degrees(node.rejected_camera_boxes[0][1]), -15, delta=0.2)
        node.now_sec = lambda: 1.8
        node.gate.bearing, node.gate.t = math.radians(-28), 1.4
        node.scan_points = [(math.radians(deg), 0.95) for deg in range(-35, -21)]
        node.scan_time = 1.8
        predicted, pr = node.gate._predict(1.8)
        self.assertGreaterEqual(abs(predicted), node.edge_rad)
        self.assertLessEqual(abs(1.8 - node.scan_time), node.scan_max_age)
        self.assertIsNotNone(_load().lidar_track(node.scan_points, predicted, pr, math.radians(25), 0.5))
        before = len(node.published)
        node.track_with_lidar()
        self.assertEqual(len(node.published), before + 1)
        self.assertFalse(node.camera_lidar_conflict)

        # The same box is 24 deg from a -39 deg edge candidate: it is the newest box, so it blocks at any age
        # (round 8), although a person could have walked there in 0.5 s.
        node.published.clear()
        node.gate.bearing, node.gate.t = math.radians(-39), 1.4
        node.scan_points = [(math.radians(deg), 0.95) for deg in range(-46, -32)]
        node.scan_time = 1.8
        predicted, pr = node.gate._predict(1.8)
        self.assertGreaterEqual(abs(predicted), node.edge_rad)
        self.assertLessEqual(abs(1.8 - node.scan_time), node.scan_max_age)
        self.assertIsNotNone(_load().lidar_track(node.scan_points, predicted, pr, math.radians(25), 0.5))
        before = len(node.published)
        node.track_with_lidar()
        self.assertEqual(len(node.published), before)
        self.assertTrue(node.camera_lidar_conflict)
        self.assertIn('newest=1', next(l for l in node.logs if l.startswith('[CONFLICT] on')))

    def test_nearer_opposite_box_range_mismatch_blocks_edge_track(self):
        self._assert_opposite_box_blocks_edge_track(0.40)

    def test_farther_opposite_box_range_mismatch_blocks_edge_track(self):
        self._assert_opposite_box_blocks_edge_track(1.55)

    def _assert_opposite_box_blocks_edge_track(self, box_range):
        _, node = make_node()
        node.gate.accept(0.0, 0.0, 0.95)
        node.gate.accept(1.2, 0.0, 0.95)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(3), 0.95, 1.2
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.last_target = (320, 240, 4, 0.95)
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(3)
        b = math.radians(-20)
        node.gate.ambiguous_until = 1.5
        node.scan_points = scan(person(box_range * math.cos(b), box_range * math.sin(b)))
        node.scan_time = 1.3
        node.buf_lidar.append((1.3, [box_range]))
        cx = int(round(320 - 320 / math.tan(math.radians(35)) * math.tan(b)))
        node.try_sync_from_yolo(1.3, cx, 240, 4)
        self.assertEqual(node.last_camera_fix, 1.2)
        self.assertTrue(node.rejected_camera_boxes)
        # Keep this contradiction outside the configured walking-speed envelope.
        node.rejected_camera_boxes[0] = (1.75, node.rejected_camera_boxes[0][1],
                                         node.rejected_camera_boxes[0][2])
        node.gate.bearing, node.gate.t = math.radians(31), 1.4
        node.now_sec = lambda: 1.8
        node.scan_points = [(math.radians(deg), 0.95) for deg in range(42, 56)]
        node.scan_time = 1.8
        predicted, pr = node.gate._predict(1.8)
        self.assertGreaterEqual(abs(predicted), node.edge_rad)
        self.assertLessEqual(abs(1.8 - node.scan_time), node.scan_max_age)
        self.assertIsNotNone(_load().lidar_track(node.scan_points, predicted, pr, math.radians(25), 0.5))
        before = len(node.published)
        node.track_with_lidar()
        self.assertEqual(len(node.published), before)  # 0.05 s old box, about 1 m away: no one walks that fast
        self.assertTrue(node.camera_lidar_conflict)

    def test_conflict_separation_parameter_requires_positive_finite_below_hfov(self):
        for value in (-1.0, 0.0, float('nan'), self.HFOV):
            with self.subTest(value=value), self.assertRaises(ValueError):
                make_node(lidar_conflict_sep_deg=value)
        for value in (-1.0, float('nan')):
            with self.subTest(behind=value), self.assertRaises(ValueError):
                make_node(lidar_conflict_behind_m=value)

    def test_removed_walk_parameters_are_absent_and_last_fix_guard_is_listed(self):
        _, node = make_node()
        for name in ('lidar_conflict_speed_mps', 'lidar_conflict_turn_rate',
                     'lidar_conflict_margin_m'):
            self.assertNotIn(name, node.parameters)
        self.assertTrue(node.parameters['lidar_last_fix_guard'])
        gate_line = next(line for line in node.logs if line.startswith('[GATE]'))
        self.assertIn('lidar_last_fix_guard=1', gate_line)
        self.assertNotIn('lidar_conflict_speed_mps', gate_line)
        self.assertNotIn('lidar_conflict_turn_rate', gate_line)
        self.assertNotIn('lidar_conflict_margin_m', gate_line)

    def test_unconfirmed_newest_box_does_not_demote_robot_day_conflict(self):
        real = [(1.2, -6.9, 0.92), (1.365, -17.3, 0.89),
                (1.567, -26.6, 0.89), (1.721, -30.5, 0.87)]
        extras = ((1.821, 5.0, math.inf), (1.821, 7.0, math.inf),
                  # contradicts the +28 deg track and is unconfirmed: the boxes within 0.5 s (-26.6, -30.5) are
                  # over 20 deg away, so 33d4a0e made it the newest and demoted -30.5 to the walk rule
                  (2.051, 0.0, math.inf))
        for extra in extras:
            with self.subTest(extra=extra):
                _, node = make_node(lidar_assist=False)
                node.gate.accept(0.0, 0.0, 0.92)
                node.gate.accept(1.2, 0.0, 0.92)
                node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(27.9)
                node.last_target = (320, 240, 4, 0.92)
                node.rejected_camera_boxes = [(t, math.radians(b), r) for t, b, r in real + [extra]]
                now = extra[0] + 0.195
                node.gate.bearing, node.gate.range, node.gate.t = math.radians(27.9), 0.92, now
                node.gate.bearing_rate = node.gate.range_rate = 0.0
                node.now_sec = lambda: now
                node.scan_points = [(math.radians(b), 0.92) for b in range(21, 36)]
                node.scan_time = now
                node.track_with_lidar()
                self.assertEqual(node.published, [])
                self.assertTrue(node.camera_lidar_conflict)
                self.assertIn('reason=memory-track', next(x for x in node.logs if x.startswith('[CONFLICT] on')))

    def test_nonfinite_lidar_range_returns_older_ranged_contradiction(self):
        _, node = make_node(lidar_assist=False)
        node.last_camera_fix = 0.0
        node.rejected_camera_boxes = [(1.0, math.radians(-30), 0.9),
                                      (1.1, math.radians(5), math.inf)]
        conflict = node._rejected_box_conflicts(1.2, math.radians(30), lidar_range=float('nan'))
        self.assertIsNotNone(conflict)
        self.assertAlmostEqual(math.degrees(conflict[0]), -30.0)

    def test_same_frame_give_way_excludes_only_handled_box(self):
        _, node = make_node(lidar_assist=False)
        node.last_camera_fix = 1.0
        node.rejected_camera_boxes = [(1.2, math.radians(-30), 0.9),
                                      (1.2, math.radians(-5), 0.9)]
        conflict = node._rejected_box_conflicts(1.3, math.radians(30), exclude_time=1.2,
                                                exclude_bearing=math.radians(-5), lidar_range=0.9)
        self.assertIsNotNone(conflict)
        self.assertAlmostEqual(math.degrees(conflict[0]), -30.0)

    def test_last_fix_guard_blocks_nonassisted_drift_once_and_can_be_disabled(self):
        _, node = make_node(lidar_assist=False)
        node.gate.accept(0.0, 0.0, 0.9)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(37), 0.9, 2.0
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.last_camera_fix, node.last_camera_bearing = 1.53, math.radians(3.0)
        node.last_target = (320, 240, 4, 0.9)
        node.now_sec = lambda: 2.0
        node.scan_points = [(math.radians(b), 0.9) for b in range(30, 45)]
        node.scan_time = 2.0
        self.assertLess(abs(node.last_camera_bearing), node.edge_rad)
        self.assertGreaterEqual(abs(node.gate._predict(2.0)[0]), node.edge_rad)
        candidate = _load().lidar_track(node.scan_points, node.gate._predict(2.0)[0], 0.9,
                                        math.radians(25), 0.5)
        self.assertIsNotNone(candidate)
        gate_before = (node.gate.bearing, node.gate.range, node.gate.t)
        node.track_with_lidar()
        self.assertEqual(node.published, [])
        self.assertFalse(node.camera_lidar_conflict)
        self.assertEqual((node.gate.bearing, node.gate.range, node.gate.t), gate_before)
        self.assertEqual(sum('[CONFLICT] last-fix' in x for x in node.logs), 1)
        node.track_with_lidar()
        self.assertEqual(sum('[CONFLICT] last-fix' in x for x in node.logs), 1)
        node.lidar_last_fix_guard = False
        node.track_with_lidar()
        self.assertTrue(node.published)

    def test_last_fix_guard_allows_outward_edge_exit(self):
        for fix_deg, cluster_deg in ((29.8, 55.5), (27.6, 49.0)):
            with self.subTest(fix_deg=fix_deg, cluster_deg=cluster_deg):
                _, node = make_node(lidar_assist=False)
                node.gate.accept(0.0, 0.0, 0.9)
                node.gate.bearing, node.gate.range, node.gate.t = math.radians(cluster_deg - 18), 0.9, 2.0
                node.gate.bearing_rate = node.gate.range_rate = 0.0
                node.last_camera_fix, node.last_camera_bearing = 1.53, math.radians(fix_deg)
                node.assist_last = None
                node.covered_fix = None
                node.last_target = (320, 240, 4, 0.9)
                node.now_sec = lambda: 2.0
                node.scan_points = [(math.radians(cluster_deg + k), 0.9) for k in range(-7, 7)]
                node.scan_time = 2.0
                predicted = node.gate._predict(2.0)[0]
                candidate = _load().lidar_track(node.scan_points, predicted, 0.9,
                                                math.radians(25), 0.5)
                self.assertGreaterEqual(abs(math.radians(fix_deg)), node.edge_rad)
                self.assertGreaterEqual(abs(predicted), node.edge_rad)
                self.assertIsNotNone(candidate)
                self.assertGreater(candidate[0] * math.radians(fix_deg), 0)
                self.assertGreaterEqual(abs(candidate[0]), abs(math.radians(fix_deg)))
                node.track_with_lidar()
                self.assertTrue(node.published)
                self.assertFalse(any('[CONFLICT] last-fix' in x for x in node.logs))

    def _covered_motion_node(self, cluster_deg, gap=0.14, first_deg=9.3, last_deg=3.0, cluster_range=1.3):
        _, node = make_node(lidar_assist=False)
        node.gate.accept(0.0, math.radians(9.3), 0.95)
        node.gate.accept(1.0, math.radians(9.3), 0.95)
        node.last_target = (320, 240, 4, 0.95)
        f = (WalkUpTest.W / 2.0) / math.tan(math.radians(WalkUpTest.HFOV) / 2.0)
        for t, deg in ((1.2, first_deg), (1.2 + gap, last_deg)):
            b = math.radians(deg)
            cx = int(round(WalkUpTest.W / 2.0 - f * math.tan(b)))
            # person() returns its front 0.2 m nearer than its centre: the camera range is 0.95 m
            node.scan_points = scan(person(1.15 * math.cos(b), 1.15 * math.sin(b)))
            node.scan_time = t
            node.buf_lidar.clear()
            node.buf_lidar.append((t, [0.95]))
            node.try_sync_from_yolo(t, cx, 240, 4)
        # The gate's predicted range ran out past the person's own return, as on E6 four drops.
        self.assertEqual(node.last_camera_fix, 1.2 + gap)  # both fixes were accepted
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(last_deg), 1.45, 1.7
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.now_sec = lambda: 1.2 + gap + 0.4  # covered-speed limit 1.5 * 0.4 + 0.15 = 0.75 m
        # the person's own return at the last camera bearing is the "cover"
        node.scan_points = [(math.radians(last_deg), 0.95)] + [
            (math.radians(cluster_deg + k), cluster_range) for k in range(-4, 5)]
        node.scan_time = 1.2 + gap + 0.4
        node.published.clear()  # the two camera fixes published; only the LiDAR track is under test
        return node

    def test_covered_motion_guard_refuses_cluster_against_camera_motion(self):
        node = self._covered_motion_node(36.7)
        self.assertIsNotNone(_load().lidar_track(node.scan_points[1:], math.radians(3), 1.45,
                                                math.radians(40), 1.2))
        node.track_with_lidar()
        self.assertEqual(node.covered_fix, node.last_camera_fix)
        self.assertEqual(node.published, [])
        self.assertIsNone(node.assist_last)
        lines = [line for line in node.logs if 'covered-motion' in line]
        self.assertEqual(len(lines), 1)
        self.assertIn('motion=known', lines[0])
        self.assertTrue(any(line.startswith('[COVER] on') for line in node.logs))

    def test_covered_motion_guard_allows_cluster_with_camera_motion(self):
        node = self._covered_motion_node(-25.0)
        self.assertIsNotNone(node.prev_camera_bearing)
        self.assertGreaterEqual(abs(node.last_camera_bearing - node.prev_camera_bearing),
                                node.lidar_covered_motion_deadband)
        node.track_with_lidar()
        self.assertTrue(node.published)  # with M1 (prev always None) motion is unknown and -25 deg is filtered
        self.assertFalse(any('covered-motion' in line for line in node.logs))

    def test_refused_cluster_nearer_the_prediction_no_longer_hides_a_valid_one(self):
        # Audit r11 finding 4: lidar_track returns only the best cluster. The against-motion +25 deg cluster is
        # nearer the prediction (3 deg) than the with-motion -20 deg one, so a refusal after choosing hid -20.
        node = self._covered_motion_node(-20.0)
        node.scan_points = [(math.radians(3.0), 0.95)] + [
            (math.radians(25.0 + k), 1.3) for k in range(-4, 5)] + [
            (math.radians(-20.0 + k), 1.3) for k in range(-4, 5)]
        node.track_with_lidar()
        self.assertEqual(len(node.published), 1)  # on the first tick
        cx = node.published[0][0]
        self.assertGreater(cx, node.image_width / 2.0)  # right of centre: the -20 deg cluster
        lines = [line for line in node.logs if 'covered-motion' in line]
        self.assertEqual(len(lines), 1)
        self.assertIn('cluster=25.0deg', lines[0])
        self.assertIn('motion=known', lines[0])

    def test_covered_motion_deadband_marks_small_motion_unknown_and_boundary_known(self):
        small = self._covered_motion_node(-25.0, gap=0.14, last_deg=7.4)
        # Accepted camera bearings differ by 1.9 degrees, below the configured 2 degree deadband.
        small.track_with_lidar()
        self.assertFalse(small.published)
        self.assertTrue(any('motion=unknown' in line for line in small.logs if 'covered-motion' in line))

        known = self._covered_motion_node(-25.0, gap=0.14, last_deg=7.2)
        self.assertGreaterEqual(abs(known.last_camera_bearing - known.prev_camera_bearing),
                                known.lidar_covered_motion_deadband)
        known.track_with_lidar()
        self.assertTrue(known.published)

    def test_covered_motion_1_2_second_gap_has_unknown_motion(self):
        node = self._covered_motion_node(-25.0, gap=1.2)
        self.assertIsNone(node.prev_camera_bearing)
        node.track_with_lidar()
        self.assertFalse(node.published)
        self.assertTrue(any('motion=unknown' in line for line in node.logs if 'covered-motion' in line))

    def test_stationary_covered_camera_keeps_separation_band_only(self):
        near = self._covered_motion_node(15.0, first_deg=9.3, last_deg=9.3)
        near.track_with_lidar()
        self.assertTrue(near.published)

        far = self._covered_motion_node(36.7, first_deg=9.3, last_deg=9.3)
        far.track_with_lidar()
        self.assertFalse(far.published)
        self.assertTrue(any('motion=unknown' in line for line in far.logs if 'covered-motion' in line))

    def test_covered_speed_bound_refuses_far_cluster_and_allows_inside_bound(self):
        # with the camera's motion, but 0.91 m from the last camera position (3 deg, 0.95 m) after 0.4 s
        far = self._covered_motion_node(-35.0, cluster_range=1.45)
        far.track_with_lidar()
        self.assertFalse(far.published)
        self.assertEqual(sum('covered-speed' in line for line in far.logs), 1)
        self.assertFalse(any('covered-motion' in line for line in far.logs))

        near = self._covered_motion_node(-25.0)
        near.track_with_lidar()
        self.assertTrue(near.published)

    def test_covered_motion_guard_without_previous_fix_keeps_only_nearby_cluster(self):
        node = self._covered_motion_node(36.7, gap=1.2)
        self.assertIsNone(node.prev_camera_bearing)
        node.track_with_lidar()
        self.assertFalse(node.published)
        self.assertTrue(any('covered-motion' in line and 'motion=unknown' in line for line in node.logs))

    def test_new_lidar_parameter_validation(self):
        invalid = (
            ('lidar_covered_motion_deadband_deg', -1.0),
            ('lidar_covered_motion_deadband_deg', 20.0),
            ('lidar_covered_motion_deadband_deg', math.nan),
            ('lidar_assist_ref_max_s', 0.0),
            ('lidar_assist_ref_max_s', math.inf),
            ('lidar_out_of_view_max_s', 0.0),
            ('lidar_out_of_view_max_s', math.nan),
            ('lidar_out_of_view_hard_max_s', math.nan),
            ('lidar_out_of_view_hard_max_s', 1.9),
            ('lidar_out_of_view_closing_deg', 0.0),
            ('lidar_out_of_view_closing_deg', math.inf),
            ('lidar_max_bearing_deg', 35.0),
            ('lidar_max_bearing_deg', 181.0),
            ('lidar_max_bearing_deg', math.inf),
        )
        for name, value in invalid:
            with self.subTest(name=name, value=value):
                with self.assertRaisesRegex(ValueError, name):
                    make_node(**{name: value})

    def test_closing_out_of_view_chain_is_followed_to_hard_cap(self):
        node, step = self._out_of_view_steps(lambda age: 70.0 - 15.0 * max(0.0, age - 1.5))
        ages = self._step_out_of_view_ticks(step, 3.0)
        # every tick, the first one past 2.0 s included
        self.assertEqual([a for a in ages if a >= 2.0], [k / 10.0 for k in range(20, 31)])
        self.assertEqual(sum(line.startswith('[LIDAR] extended follow') for line in node.logs), 1)
        self.assertFalse(any(line.startswith('[LIDAR] out-of-view stop') for line in node.logs))
        self.assertEqual(node.lidar_chain[-1][0], node.scan_time)

    def test_out_of_view_extension_has_hard_cap(self):
        node, step = self._out_of_view_steps(lambda age: 70.0 - 6.2 * age)
        ages = self._step_out_of_view_ticks(step, 4.0)  # 45.2 deg at 4.0 s: still out of view
        self.assertIn(3.4, ages)
        self.assertLessEqual(max(ages), 3.5)
        self.assertTrue(any('reason=age detail=cap' in line for line in node.logs))

    def test_out_of_view_constant_bearing_stops_as_not_closing(self):
        node, step = self._out_of_view_steps(lambda age: 60.0)
        self.assertEqual(max(self._step_out_of_view_ticks(step, 4.0)), 2.0)
        self.assertTrue(any('reason=age detail=not-closing' in line for line in node.logs))

    def test_out_of_view_opening_bearing_stops_as_not_closing(self):
        node, step = self._out_of_view_steps(lambda age: 55.0 + age)
        self.assertEqual(max(self._step_out_of_view_ticks(step, 4.0)), 2.0)
        self.assertTrue(any('reason=age detail=not-closing' in line for line in node.logs))

    def test_out_of_view_chain_gap_cannot_restart_without_camera_fix(self):
        node, step = self._out_of_view_steps(lambda age: 70.0 - 15.0 * max(0.0, age - 1.5))
        ages = self._step_out_of_view_ticks(step, 3.5, skipped=(2.0, 2.1, 2.2, 2.3))
        self.assertEqual(max(ages), 1.9)
        self.assertFalse(any(line.startswith('[LIDAR] extended follow') for line in node.logs))
        self.assertTrue(any('detail=gap' in line for line in node.logs))
        # Refused ticks publish no evidence; a broken chain cannot rebuild the 0.5 s closing window.

    def test_chain_restarts_after_a_gap_before_the_soft_limit(self):
        # 1.3 -> 1.8 s is not continuous: the closing history must start at 1.8 s, so 2.1 s has none
        node, step = self._out_of_view_steps(lambda age: 70.0 - 15.0 * max(0.0, age - 1.0))
        ages = self._step_out_of_view_ticks(step, 3.0, skipped=(1.4, 1.5, 1.6, 1.7))
        self.assertIn(1.8, ages)
        self.assertEqual(max(ages), 2.0)
        self.assertTrue(any('detail=not-closing' in line for line in node.logs))

    def test_out_of_view_other_side_is_refused(self):
        node, step = self._out_of_view_steps(
            lambda age: 70.0 - 15.0 * max(0.0, age - 1.0) if age < 2.25 else -40.0)
        ages = self._step_out_of_view_ticks(step, 2.5)
        self.assertEqual(max(ages), 2.2)
        self.assertTrue(any('detail=side' in line for line in node.logs))

    def test_extension_holds_for_the_assist_and_both_stop_at_the_cap(self):
        # walks out of the image 10 deg a tick, so the assist itself follows every scan, then closes slowly
        node, step = self._out_of_view_steps(
            lambda age: min(70.0, 3.0 + 100.0 * age) if age < 1.5 else 70.0 - 6.5 * (age - 1.5), assist=True)
        ages = self._step_out_of_view_ticks(step, 2.9)
        self.assertEqual([a for a in ages if a >= 2.0], [k / 10.0 for k in range(20, 30)])
        self.assertEqual(node.assist_last[0], node.scan_time)
        self.assertFalse(any(line.startswith('[LIDAR] out-of-view stop') for line in node.logs))
        for k in range(30, 41):
            step(k / 10.0)
        self.assertLessEqual(node.assist_last[0] - node.last_camera_fix, 3.5 + 1e-6)
        self.assertLessEqual(node.lidar_chain[-1][0] - node.last_camera_fix, 3.5 + 1e-6)

    def test_out_of_view_jump_refusal_does_not_move_gate(self):
        node, step = self._out_of_view_steps(lambda age: 70.0 - 15.0 * age)
        self._step_out_of_view_ticks(step, 2.0)
        node.scan_points = [(math.radians(40.0 + k), 1.8) for k in range(-6, 7)]
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(40.0), 1.8, node.scan_time
        candidate_time = node.last_camera_fix + 2.1
        node.scan_time = candidate_time
        node.now_sec = lambda: candidate_time
        node.gate.t = candidate_time
        before = (node.gate.bearing, node.gate.range, node.gate.t)
        chain, published = list(node.lidar_chain), len(node.published)
        node.track_with_lidar()
        self.assertEqual((node.gate.bearing, node.gate.range, node.gate.t), before)
        self.assertEqual((node.lidar_chain, len(node.published)), (chain, published))
        self.assertTrue(any('detail=jump' in line for line in node.logs))

    def test_reused_scan_does_not_append_chain_entry(self):
        node, step = self._out_of_view_steps(lambda age: 70.0 - 15.0 * age)
        self.assertTrue(step(0.4))
        count = len(node.lidar_chain)
        # Calling the track path again without advancing scan_time cannot add evidence.
        node.now_sec = lambda: node.scan_time
        node.track_with_lidar()
        self.assertEqual(len(node.lidar_chain), count)

    def test_accepted_camera_fix_clears_lidar_chain(self):
        node, step = self._out_of_view_steps(lambda age: 70.0 - 15.0 * age)
        step(0.4)
        self.assertTrue(node.lidar_chain)
        b = math.radians(3.0)
        node.scan_points = scan(person(1.15 * math.cos(b), 1.15 * math.sin(b)))
        node.scan_time = 1.8
        node.buf_lidar.append((1.8, [0.95]))
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        node.gate.bearing, node.gate.range, node.gate.t = b, 0.95, 1.8
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.try_sync_from_yolo(1.8, int(round(self.W / 2.0 - f * math.tan(b))), 240, 4)
        self.assertEqual(node.last_camera_fix, 1.8)
        self.assertFalse(node.lidar_chain)

    def test_equal_out_of_view_limits_disable_extension(self):
        node, step = self._out_of_view_steps(
            lambda age: 70.0 - 15.0 * max(0.0, age - 1.5), hard_max=2.0)
        self.assertEqual(max(self._step_out_of_view_ticks(step, 3.0)), 2.0)
        self.assertFalse(any(line.startswith('[LIDAR] extended follow') for line in node.logs))
        self.assertTrue(any(line.startswith('[LIDAR] out-of-view stop') for line in node.logs))

    def test_out_of_view_age_and_bearing_limits_log_once_and_leave_gate_unchanged(self):
        for bearing_deg, age, reason, should_publish in ((-50, 1.5, 'age', True),
                                                          (-50, 2.5, 'age', False),
                                                          (-100, 1.5, 'bearing', False)):
            with self.subTest(bearing=bearing_deg, age=age):
                _, node = make_node(lidar_assist=False, lidar_last_fix_guard=False)
                node.gate.accept(0.0, 0.0, 0.9)
                node.gate.bearing, node.gate.range, node.gate.t = math.radians(bearing_deg), 0.9, 1.2
                node.gate.bearing_rate = node.gate.range_rate = 0.0
                node.last_camera_fix, node.last_camera_bearing = 1.0, math.radians(3.0)
                node.last_target = (320, 240, 4, 0.9)
                node.now_sec = lambda: 1.0 + age
                node.scan_points = [(math.radians(bearing_deg + k), 0.9) for k in range(-6, 7)]  # 0.19 m wide
                node.scan_time = 1.0 + age
                before = (node.gate.bearing, node.gate.range, node.gate.t)
                node.track_with_lidar()
                self.assertEqual(bool(node.published), should_publish)
                if not should_publish:
                    self.assertEqual((node.gate.bearing, node.gate.range, node.gate.t), before)
                    self.assertEqual(sum(f'reason={reason}' in line for line in node.logs), 1)

    def test_assist_reference_age_cap_and_out_of_view_bearing_stop(self):
        def probe(cap):
            _, node = make_node(lidar_assist=True, lidar_assist_ref_max_s=cap)
            node.gate.accept(0.0, math.radians(3.0), 0.95)
            node.gate.accept(1.2, math.radians(3.0), 0.95)
            self.assertTrue(node.gate.locked)
            # 1.0 s after the camera fix (3 deg, 0.95 m) the person is at 60 deg, front 1.0 m: 0.93 m away,
            # inside the old walking bound (1.5 * 1.0 + 0.08 = 1.58 m), outside the capped one (0.83 m)
            node.gate.bearing, node.gate.range, node.gate.t = math.radians(60.0), 1.2, 2.2
            node.gate.bearing_rate = node.gate.range_rate = 0.0
            node.last_target = (320, 240, 4, 0.95)
            node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(3.0)
            node.now_sec = lambda: 2.2
            node.scan_points = scan(person(1.2 * math.cos(math.radians(60.0)), 1.2 * math.sin(math.radians(60.0))))
            node.scan_time = 2.2
            node.assist_scan_time = None
            return node
        self.assertIsNotNone(probe(cap=100.0).assist_with_lidar())  # precondition: only the cap refuses it
        node = probe(cap=0.5)
        before = (node.gate.bearing, node.gate.range, node.gate.t)
        self.assertIsNone(node.assist_with_lidar())
        self.assertEqual((node.gate.bearing, node.gate.range, node.gate.t), before)
        self.assertFalse(any('out-of-view' in line for line in node.logs))  # in time and bearing limits

        _, far = make_node(lidar_assist=True)
        far.gate.accept(0.0, math.radians(-3.0), 1.0)
        far.gate.accept(1.0, math.radians(-3.0), 1.0)
        self.assertTrue(far.gate.locked)
        far.gate.bearing, far.gate.range, far.gate.t = math.radians(-100.0), 1.0, 1.2
        far.gate.bearing_rate = far.gate.range_rate = 0.0
        far.last_target = (320, 240, 4, 1.0)
        far.last_camera_fix, far.last_camera_bearing = 1.0, math.radians(-30.0)
        far.now_sec = lambda: 1.5
        # scan() covers only +-90 deg: put the person-sized cluster behind the robot directly (0.21 m wide)
        far.scan_points = [(math.radians(-100.0 + k), 1.0) for k in range(-6, 7)]
        far.scan_time = 1.5
        self.assertIsNone(far.assist_with_lidar())
        self.assertEqual(sum('reason=bearing' in line for line in far.logs), 1)

    def test_assist_takes_a_fast_side_step_but_its_fix_never_waives_the_edge_guard(self):
        _, node = make_node(lidar_assist=True, lidar_assist_speed_mps=10.0)
        node.gate.accept(0.0, math.radians(3.0), 1.0)
        node.gate.accept(1.2, math.radians(3.0), 1.0)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(26.0), 1.0, 1.5
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.last_target = (320, 240, 4, 1.0)
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(3.0)
        node.now_sec = lambda: 1.5
        node.scan_points = scan(person(math.cos(math.radians(28.5)), math.sin(math.radians(28.5))))
        node.scan_time = 1.5
        node.assist_scan_time = None
        predicted, pr = node.gate._predict(1.5)
        candidate = _load().lidar_track(node.scan_points, predicted, pr,
                                        math.atan2(node.assist_dist, max(pr, 0.3)),
                                        node.assist_dist, width_m=(0.05, 0.8))
        self.assertIsNotNone(candidate)
        self.assertAlmostEqual(math.degrees(candidate[0]), 28.5, delta=1.0)
        self.assertIsNotNone(node.assist_with_lidar())
        self.assertAlmostEqual(math.degrees(node.assist_last[1]), 28.5, delta=1.0)
        self.assertGreater(node.assist_last[0], node.last_camera_fix)

        node.now_sec = lambda: 1.6
        node.scan_points = scan(person(math.cos(math.radians(55.0)), math.sin(math.radians(55.0))))
        node.scan_time = 1.6
        # Keep the +55 degree candidate inside the normal 25 degree search window.
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(30.0), 1.0, 1.6
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        predicted, pr = node.gate._predict(1.6)
        candidate = _load().lidar_track(node.scan_points, predicted, pr, math.radians(25.0), 0.5)
        self.assertIsNotNone(candidate)
        node.track_with_lidar()
        self.assertEqual(node.published, [])
        lines = [line for line in node.logs if '[CONFLICT] last-fix' in line]
        self.assertEqual(len(lines), 1)
        self.assertIn('source=assist', lines[0])
        self.assertFalse(any('edge-exit allowed' in line for line in node.logs))

    def test_assist_accepts_a_21_degree_side_step(self):
        _, node = make_node(lidar_assist=True, lidar_assist_speed_mps=10.0)
        node.gate.accept(0.0, math.radians(2.5), 0.8)
        node.gate.accept(1.2, math.radians(2.5), 0.8)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(23.5), 0.8, 1.2
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.last_target = (320, 240, 4, 0.8)
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(2.5)
        node.now_sec = lambda: 1.6
        node.scan_points = scan(person(math.cos(math.radians(23.5)), math.sin(math.radians(23.5))))
        node.scan_time = 1.6
        node.assist_scan_time = None

        accepted = node.assist_with_lidar()

        self.assertIsNotNone(accepted)
        self.assertAlmostEqual(math.degrees(node.assist_last[1]), 23.5, delta=1.0)
        self.assertFalse(any('assist-jump' in line for line in node.logs))

    def test_assist_step_chain_continues_from_latest_fix(self):
        _, node = make_node(lidar_assist=True, lidar_assist_speed_mps=10.0)
        # person() at 1.0 m returns its front at 0.8 m: fix the target at that range, as the camera's box would
        node.gate.accept(0.0, math.radians(-7.0), 0.8)
        node.gate.accept(1.2, math.radians(-7.0), 0.8)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(-7.0), 0.8, 1.2
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.last_target = (320, 240, 4, 0.8)
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(-7.0)
        # small steps, as on E6 (-17 to -63 deg about 5 deg per scan); the last two are more than
        # lidar_conflict_sep_deg from the camera fix, so only the assist reference lets them through,
        # and they end in the edge band, where track_with_lidar steers by the assisted cluster
        chain = ((1.3, -12.0), (1.4, -17.0), (1.5, -22.0), (1.6, -27.0), (1.7, -32.0))
        self.assertGreater(abs(chain[-1][1] - (-7.0)), math.degrees(node.lidar_conflict_sep))
        for t, deg in chain:
            node.now_sec = lambda t=t: t
            node.scan_points = scan(person(math.cos(math.radians(deg)), math.sin(math.radians(deg))))
            node.scan_time = t
            node.assist_scan_time = None
            accepted = node.assist_with_lidar()
            self.assertIsNotNone(accepted)
            self.assertAlmostEqual(math.degrees(node.assist_last[1]), deg, delta=1.0)
        node.track_with_lidar(accepted)
        self.assertTrue(node.published)

    def test_assist_fix_does_not_qualify_for_edge_exit(self):
        for assist_fix, expected in ((True, False), (False, True)):
            with self.subTest(assist_fix=assist_fix):
                _, node = make_node(lidar_assist=False)
                node.gate.accept(0.0, math.radians(3), 0.9)
                node.gate.accept(1.2, math.radians(3), 0.9)
                node.gate.bearing, node.gate.range, node.gate.t = math.radians(55), 0.9, 2.0
                node.gate.bearing_rate = node.gate.range_rate = 0.0
                node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(3)
                node.assist_last = (1.5, math.radians(30), 0.9) if assist_fix else None
                if not assist_fix:
                    node.last_camera_fix, node.last_camera_bearing = 1.5, math.radians(30)
                node.last_target = (320, 240, 4, 0.9)
                node.now_sec = lambda: 2.0
                node.scan_points = [(math.radians(55 + k), 0.9) for k in range(-7, 8)]
                node.scan_time = 2.0
                node.track_with_lidar()
                self.assertEqual(bool(node.published), expected)
                self.assertEqual(any('edge-exit allowed' in line for line in node.logs), expected)

    def test_lidar_edge_deg_must_be_inside_half_hfov(self):
        for edge in (self.HFOV / 2.0, self.HFOV / 2.0 + 1.0):
            with self.subTest(edge=edge), self.assertRaisesRegex(ValueError, 'lidar_edge_deg'):
                make_node(lidar_edge_deg=edge)

    def test_last_fix_conflict_logs_once_per_side(self):
        _, node = make_node(lidar_assist=False)
        node.gate.accept(0.0, math.radians(3), 0.9)
        node.gate.accept(1.2, math.radians(3), 0.9)
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(3)
        node.last_target = (320, 240, 4, 0.9)
        node.now_sec = lambda: 2.0
        for center in (30, 30, -30, -30):
            node.gate.bearing, node.gate.range, node.gate.t = math.radians(center), 0.9, 2.0
            node.gate.bearing_rate = node.gate.range_rate = 0.0
            node.scan_points = [(math.radians(center + k), 0.9) for k in range(-6, 7)]
            node.scan_time = 2.0
            node.track_with_lidar()
        self.assertEqual(sum('last-fix' in line for line in node.logs), 2)

    def test_last_fix_guard_still_blocks_opposite_side_and_inward_clusters(self):
        for fix_deg, cluster_deg in ((30.0, -30.0), (32.0, 5.0)):
            with self.subTest(fix_deg=fix_deg, cluster_deg=cluster_deg):
                _, node = make_node(lidar_assist=False)
                node.gate.accept(0.0, 0.0, 0.9)
                node.gate.bearing, node.gate.range, node.gate.t = math.radians(cluster_deg), 0.9, 2.0
                node.gate.bearing_rate = node.gate.range_rate = 0.0
                node.last_camera_fix, node.last_camera_bearing = 1.53, math.radians(fix_deg)
                node.assist_last = None
                node.covered_fix = None
                node.last_target = (320, 240, 4, 0.9)
                node.now_sec = lambda: 2.0
                node.scan_points = [(math.radians(cluster_deg + k), 0.9) for k in range(-7, 8)]
                node.scan_time = 2.0
                candidate = _load().lidar_track(node.scan_points, math.radians(cluster_deg), 0.9,
                                                math.radians(25), 0.5)
                self.assertIsNotNone(candidate)
                self.assertGreaterEqual(abs(math.radians(fix_deg)), node.edge_rad)
                node.track_with_lidar()
                self.assertFalse(node.published)
                self.assertEqual(sum('[CONFLICT] last-fix' in x for x in node.logs), 1)

    def test_last_fix_guard_boundary_uses_edge_band(self):
        for offset, expected_publish in ((-0.5, False), (0.5, True)):
            with self.subTest(offset=offset):
                _, node = make_node(lidar_assist=False)
                cluster_deg = 55.0
                fix_deg = math.degrees(node.edge_rad) + offset
                node.gate.accept(0.0, 0.0, 0.9)
                node.gate.bearing, node.gate.range, node.gate.t = math.radians(cluster_deg), 0.9, 2.0
                node.gate.bearing_rate = node.gate.range_rate = 0.0
                node.last_camera_fix, node.last_camera_bearing = 1.53, math.radians(fix_deg)
                node.assist_last = None
                node.covered_fix = None
                node.last_target = (320, 240, 4, 0.9)
                node.now_sec = lambda: 2.0
                node.scan_points = [(math.radians(b), 0.9) for b in range(48, 63)]
                node.scan_time = 2.0
                predicted = node.gate._predict(2.0)[0]
                candidate = _load().lidar_track(node.scan_points, predicted, 0.9,
                                                math.radians(25), 0.5)
                self.assertIsNotNone(candidate)
                self.assertGreaterEqual(abs(predicted), node.edge_rad)
                self.assertGreaterEqual(abs(candidate[0] - math.radians(fix_deg)), node.lidar_conflict_sep)
                self.assertGreaterEqual(abs(math.radians(cluster_deg) - math.radians(fix_deg)),
                                        node.lidar_conflict_sep)
                node.track_with_lidar()
                self.assertEqual(bool(node.published), expected_publish)
                self.assertEqual(any('[CONFLICT] last-fix' in x for x in node.logs), not expected_publish)

    def test_latest_assist_fix_allows_following_cluster(self):
        _, node = make_node(lidar_assist=False)
        node.gate.accept(0.0, 0.0, 0.9)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(-30), 0.9, 1.6
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(-7)
        node.assist_last = (1.5, math.radians(-27.4), 0.9)
        node.last_target = (320, 240, 4, 0.9)
        node.now_sec = lambda: 1.8
        node.scan_points = [(math.radians(b), 0.9) for b in range(-37, -23)]
        node.scan_time = 1.8
        node.track_with_lidar()
        self.assertTrue(node.published)
        self.assertFalse(any('[CONFLICT] last-fix' in x for x in node.logs))

    def test_newest_zigzag_box_blocks_even_when_walk_feasible(self):
        _, node = make_node(lidar_assist=False)
        node.gate.accept(0.0, 0.0, 1.0)
        node.gate.accept(1.0, 0.0, 1.0)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(29.1), 0.85, 1.3
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        # last camera fix 0.7 s: the LiDAR track is allowed (more than lidar_track_after_s ago); box at 1.0 s
        node.last_camera_fix, node.last_camera_bearing = 0.7, math.radians(-5.0)
        node.last_target = (320, 240, 4, 1.0)
        node.recent_ranges = [(0.7, 1.0)]
        node.rejected_camera_boxes = [(1.0, math.radians(-7.2), 1.66)]
        node.now_sec = lambda: 1.3
        node.scan_points = [(math.radians(deg), 0.85) for deg in range(22, 37)]
        node.scan_time = 1.3
        self.assertGreaterEqual(1.3 - node.last_camera_fix, node.lidar_after)
        self.assertGreaterEqual(abs(node.gate._predict(1.3)[0]), node.edge_rad)
        self.assertIsNotNone(_load().lidar_track(node.scan_points, math.radians(29.1), 0.85,
                                                 math.radians(25), 0.5))
        before = len(node.published)
        node.track_with_lidar()
        self.assertEqual(len(node.published), before)
        self.assertTrue(node.camera_lidar_conflict)

    def test_person_straight_ahead_box_blocks_far_edge_at_any_age(self):
        _, node = make_node(lidar_assist=False)
        node.last_camera_fix = 0.0
        node.last_target = (320, 240, 4, 0.95)
        node.rejected_camera_boxes = [(0.1, math.radians(-2), 0.95)]
        self.assertIsNotNone(node._rejected_box_conflicts(0.6, math.radians(-31), lidar_range=0.95))
        self.assertIsNotNone(node._rejected_box_conflicts(0.1 + 0.9 * node.lidar_max,
                                                          math.radians(-31), lidar_range=0.95))

    def test_missed_last_frame_keeps_newest_box_as_conflict(self):
        for missing in (1, 2):
            with self.subTest(missing=missing):
                _, node = make_node(lidar_assist=False)
                node.gate.accept(0.0, 0.0, 0.92)
                node.gate.accept(1.2, 0.0, 0.92)
                node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(3)
                node.last_target = (320, 240, 4, 0.92)
                times = (1.2, 1.365, 1.567, 1.721)
                bearings = (-6.9, -17.3, -26.6, -30.5)
                node.rejected_camera_boxes = [(times[i], math.radians(bearings[i]), r)
                                               for i, r in enumerate((0.92, 0.89, 0.89, 0.89))
                                               if i < 4 - missing]
                now = 1.2 + 0.739
                node.gate.bearing, node.gate.range, node.gate.t = math.radians(31), 0.92, now
                node.gate.bearing_rate = node.gate.range_rate = 0.0
                node.now_sec = lambda: now
                node.scan_points = [(math.radians(b), 0.92) for b in range(21, 36)]
                node.scan_time = now
                self.assertGreaterEqual(abs(node.gate._predict(now)[0]), node.edge_rad)
                self.assertIsNotNone(_load().lidar_track(node.scan_points, math.radians(27.9), 0.92,
                                                         math.radians(25), 0.5))
                node.track_with_lidar()
                self.assertEqual(node.published, [])
                self.assertTrue(node.camera_lidar_conflict)
                line = next(item for item in node.logs if item.startswith('[CONFLICT] on'))
                self.assertIn('newest=1', line)

    def test_unconfirmed_newest_box_does_not_demote_older_usable_conflict(self):
        _, node = make_node(lidar_assist=False)
        node.last_camera_fix = 0.0
        node.last_target = (320, 240, 4, 0.95)
        node.rejected_camera_boxes = [(1.15, math.radians(5), 0.95),
                                      (1.2, math.radians(-30), math.inf)]
        conflict = node._rejected_box_conflicts(1.3, math.radians(30), lidar_range=0.95)
        self.assertIsNotNone(conflict)
        self.assertAlmostEqual(math.degrees(conflict[0]), 5.0)
        self.assertTrue(conflict[4])

    def test_newer_box_near_the_drifted_track_does_not_demote_the_real_contradiction(self):
        # Round-8 audit finding 1: robot-day boxes, then a newer rejected box near the drifted +27.9 deg track
        # (a false positive, a bystander the track drifted onto, or the target's own box at +10 deg).
        t0 = 1.2
        real = [(t0, -6.9, 0.92), (t0 + 0.165, -17.3, 0.89), (t0 + 0.367, -26.6, 0.89), (t0 + 0.521, -30.5, 0.87)]
        for label, extra in (('later frame, ranged', (t0 + 0.6, 22.0, 1.6)),
                             ('later frame, unranged', (t0 + 0.6, 22.0, math.inf)),
                             ('same frame, after', (t0 + 0.522, 22.0, 1.6)),
                             ('same frame, before', (t0 + 0.520, 22.0, 1.6)),
                             ('own box at +10 deg', (t0 + 0.6, 10.0, 0.95))):
            with self.subTest(label):
                _, node = make_node(lidar_assist=False)
                node.last_camera_fix = t0
                node.last_target = (320, 240, 4, 0.92)
                node.rejected_camera_boxes = [(t, math.radians(b), r) for t, b, r in real + [extra]]
                self.assertLessEqual(abs(math.radians(extra[1]) - math.radians(27.9)), node.lidar_conflict_sep)
                for age_after_extra in (0.195, 0.4, 0.8):
                    now = extra[0] + age_after_extra
                    conflict = node._rejected_box_conflicts(now, math.radians(27.9), lidar_range=0.92)
                    self.assertIsNotNone(conflict, f'{label} at +{age_after_extra} s')
                    self.assertAlmostEqual(math.degrees(conflict[0]), -30.5)
                    self.assertTrue(conflict[4])  # the real -30.5 deg box is still the newest contradiction

    def test_background_ranged_box_is_remembered_unranged_and_requires_confirmation(self):
        _, node = make_node(lidar_assist=False)
        node.gate.accept(0.0, 0.0, 0.95)
        node.gate.accept(1.2, 0.0, 0.95)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(3), 0.95, 1.2
        node.last_target = (320, 240, 4, 0.95)
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(3)
        bearing = math.radians(-30.5)
        node.gate.ambiguous_until = 1.5
        node.scan_points = scan(person(3.0 * math.cos(bearing), 3.0 * math.sin(bearing)))  # beyond pr + 1.5 m
        node.scan_time = 1.3
        node.buf_lidar.append((1.3, [3.0]))
        cx = int(round(320 - 320 / math.tan(math.radians(35)) * math.tan(bearing)))
        node.try_sync_from_yolo(1.3, cx, 240, 4)
        self.assertEqual(node.last_camera_fix, 1.2)
        self.assertEqual(node.rejected_camera_boxes[-1][2], math.inf)
        self.assertIsNone(node._rejected_box_conflicts(1.4, math.radians(31), lidar_range=0.95))
        node.scan_points = scan(person(3.0 * math.cos(bearing), 3.0 * math.sin(bearing)))
        node.scan_time = 1.35
        node.buf_lidar.append((1.35, [3.0]))
        node.try_sync_from_yolo(1.35, cx, 240, 4)
        self.assertEqual(len(node.rejected_camera_boxes), 2)
        self.assertEqual(node.rejected_camera_boxes[-1][2], math.inf)
        self.assertIsNotNone(node._rejected_box_conflicts(1.4, math.radians(31), lidar_range=0.95))

    def _far_box_node(self, fix_time=1.2):
        """The LiDAR follows the target at +55 deg, 1.1 m, out of view. Returns (node, box, track).

        box(t, deg, range) handles one camera box; unless follow is False the LiDAR published 0.1 s before it.
        """
        _, node = make_node(lidar_assist=False, lidar_last_fix_guard=False)
        node.gate.accept(0.0, 0.0, 0.95)
        node.gate.accept(1.2, 0.0, 0.95)
        node.last_target = (320, 240, 4, 0.95)
        node.last_camera_fix, node.last_camera_bearing = fix_time, math.radians(33.0)
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        target = [(math.radians(55.0 + k), 1.1) for k in range(-6, 7)]

        def place(t):
            node.gate.bearing, node.gate.range, node.gate.t = math.radians(55.0), 1.1, t
            node.gate.bearing_rate = node.gate.range_rate = 0.0
            node.scan_time = t
            node.now_sec = lambda t=t: t

        def box(t, deg, rng, follow=True):
            if follow:
                track(t - 0.1)
            place(t)
            # rng None: the LiDAR has no return at the box
            node.scan_points = target + ([(math.radians(deg + 0.5 * k), rng) for k in range(-6, 7)] if rng else [])
            node.scan_points.sort()
            node.buf_lidar.clear()
            node.buf_lidar.append((t, [1.1]))
            before = (node.gate.bearing, node.gate.range, node.gate.t), len(node.published)
            node.try_sync_from_yolo(t, int(round(self.W / 2.0 - f * math.tan(math.radians(deg)))), 240, 4)
            self.assertEqual(((node.gate.bearing, node.gate.range, node.gate.t), len(node.published)), before)
            self.assertEqual(node.last_camera_fix, fix_time)  # rejected: it must not become a fix

        def track(t):
            place(t)
            node.scan_points = list(target)
            before = len(node.published)
            node.track_with_lidar()
            return node.published[before:]

        return node, box, track

    def test_one_far_box_does_not_stop_the_lidar_follow(self):
        # blind_corner s2, CI twin on 4e17875: a false detection at -21.7 deg, 7.13 m latched the stop while the
        # robot was turning to the real target
        node, box, track = self._far_box_node()
        box(1.8, -21.7, 7.13)
        self.assertFalse(node.camera_lidar_conflict)
        self.assertEqual(node.rejected_camera_boxes[-1][2], math.inf)  # still remembered, as unranged
        self.assertEqual(sum('[CONFLICT] far-box waiting' in line for line in node.logs), 1)
        out = track(1.85)
        self.assertEqual([p[0] for p in out], [0.0])  # the left image edge: towards the target

    def test_a_far_box_latches_at_once_when_the_target_is_no_longer_followed(self):
        # side_step s2, CI twin on 10e49a0: 0.5 s after the last published fix a far box waited, then the LiDAR
        # came back on a bush 0.9 m behind the target and the robot turned past the target
        for gap, latched in ((0.28, False), (0.32, True), (0.5, True)):
            with self.subTest(gap):
                node, box, track = self._far_box_node()
                self.assertEqual(len(track(2.2 - gap - 0.15)), 1)
                self.assertEqual(len(track(2.2 - gap)), 1)  # the newest of them counts
                box(2.2, -20.2, 9.25, follow=False)
                self.assertEqual(node.camera_lidar_conflict, latched)
                self.assertEqual(len(track(2.25)), 0 if latched else 1)

    def test_a_recent_camera_fix_counts_as_followed(self):
        # side_step s103 on 5dbcf61: camera frames come every 0.1 s and the LiDAR takes over 0.3 s after the last fix,
        # so a far box 0.30 s after it came before the LiDAR's first turn, and a limit of 0.3 s stopped the robot
        for age, latched in ((0.2, False), (0.301, False), (0.39, False), (0.41, True), (0.5, True)):
            with self.subTest(age):
                node, box, _ = self._far_box_node(fix_time=1.8 - age)
                box(1.8, -21.7, 7.13, follow=False)
                self.assertEqual(node.lidar_chain, [])
                self.assertEqual(node.camera_lidar_conflict, latched)

    def test_a_second_far_box_latches_until_an_accepted_camera_fix(self):
        node, box, track = self._far_box_node()
        box(1.8, -21.7, 7.13)
        box(1.9, -23.0, 7.2)
        self.assertTrue(node.camera_lidar_conflict)
        self.assertEqual(sum('[CONFLICT] on reason=edge' in line for line in node.logs), 1)
        self.assertEqual(track(1.95), [])
        # only an accepted camera fix releases it
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(10.0), 1.1, 2.0
        node.scan_points = [(math.radians(10.0 + k), 1.1) for k in range(-6, 7)]
        node.scan_time = 2.0
        node.buf_lidar.clear()
        node.buf_lidar.append((2.0, [1.1]))
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        node.try_sync_from_yolo(2.0, int(round(self.W / 2.0 - f * math.tan(math.radians(10.0)))), 240, 4)
        self.assertEqual(node.last_camera_fix, 2.0)
        self.assertFalse(node.camera_lidar_conflict)

    def test_a_far_box_is_not_confirmed_by_an_old_a_distant_or_a_same_frame_box(self):
        for name, first, second in (('0.6 s earlier', (1.6, -21.7), (2.2, -21.7)),
                                    ('25 deg away', (1.8, -30.0), (1.9, -5.0)),
                                    ('same frame', (1.8, -21.7), (1.8, -23.0))):
            with self.subTest(name):
                node, box, track = self._far_box_node()
                box(*first, 7.13)
                box(*second, 7.13)
                self.assertEqual(len(node.rejected_camera_boxes), 2)
                self.assertFalse(node.camera_lidar_conflict)
                self.assertEqual(len(track(second[0] + 0.05)), 1)

    def test_the_far_limit_is_the_predicted_range_plus_the_behind_margin(self):
        for rng, latched in ((2.55, True), (2.65, False)):  # 1.1 + 1.5 m
            with self.subTest(rng):
                node, box, _ = self._far_box_node()
                box(1.8, -21.7, rng)
                self.assertEqual(node.camera_lidar_conflict, latched)

    def test_a_box_without_a_lidar_return_confirms_a_far_box(self):
        node, box, _ = self._far_box_node()
        box(1.8, -21.7, None)
        self.assertFalse(node.camera_lidar_conflict)
        box(1.9, -21.7, 7.13)
        self.assertTrue(node.camera_lidar_conflict)

    def test_a_far_box_that_cannot_be_remembered_latches_at_once(self):
        # also just after lidar_track_max_s, when the last LiDAR fix is still fresh
        for followed in (None, 0.1):
            with self.subTest(followed=followed):
                node, box, _ = self._far_box_node(fix_time=1.3)
                t = 1.3 + node.lidar_max + 0.05
                if followed is not None:
                    node.lidar_chain = [(t - followed, math.radians(55.0), 1.1)]
                box(t, -21.7, 7.13, follow=False)
                self.assertEqual(node.rejected_camera_boxes, [])
                self.assertTrue(node.camera_lidar_conflict)

    def test_the_far_box_line_is_logged_once_per_camera_fix(self):
        node, box, _ = self._far_box_node()
        for t in (1.6, 2.2, 2.8):  # each alone in its 0.5 s window
            box(t, -21.7, 7.13)
        self.assertFalse(node.camera_lidar_conflict)
        self.assertEqual(sum('[CONFLICT] far-box waiting' in line for line in node.logs), 1)

    def test_assist_conflicting_newest_box_does_not_move_gate_or_latch(self):
        _, node = make_node(lidar_assist=True)
        node.gate.accept(0.0, math.radians(3), 1.0)
        node.gate.accept(1.2, math.radians(3), 1.0)
        node.last_target = (320, 240, 4, 1.0)
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(3)
        node.rejected_camera_boxes = [(1.25, math.radians(-20), 0.95)]
        candidate_b = math.radians(20)
        node.scan_points = scan(person(math.cos(candidate_b), math.sin(candidate_b)))
        node.scan_time = 1.5
        node.now_sec = lambda: 1.5
        node.assist_scan_time = None
        predicted, pr = node.gate._predict(1.5)
        candidate = _load().lidar_track(node.scan_points, predicted, pr,
                                        math.atan2(node.assist_dist, max(pr, 0.3)),
                                        node.assist_dist, width_m=(0.05, 0.8))
        self.assertIsNotNone(candidate)
        before = (node.gate.bearing, node.gate.t)
        self.assertIsNone(node.assist_with_lidar())
        self.assertEqual((node.gate.bearing, node.gate.t), before)
        self.assertFalse(node.camera_lidar_conflict)

    def test_memory_conflict_log_reports_candidate_bearing_and_newest(self):
        _, node = make_node(lidar_assist=False)
        node.gate.accept(0.0, 0.0, 0.95)
        node.gate.accept(1.2, 0.0, 0.95)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(31), 0.95, 1.8
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.last_target = (320, 240, 4, 0.95)
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(3)
        node.rejected_camera_boxes = [(1.7, math.radians(-20), 0.95)]
        node.now_sec = lambda: 1.8
        node.scan_points = [(math.radians(b), 0.95) for b in range(34, 48)]  # cluster off the +31 deg prediction
        node.scan_time = 1.8
        candidate = _load().lidar_track(node.scan_points, math.radians(31), 0.95,
                                        math.radians(25), 0.5)
        self.assertIsNotNone(candidate)
        self.assertNotAlmostEqual(math.degrees(candidate[0]), 31.0, places=1)
        node.track_with_lidar()
        line = next(item for item in node.logs if item.startswith('[CONFLICT] on'))
        self.assertIn(f'lidar_bearing={math.degrees(candidate[0]):.1f}deg', line)
        self.assertIn('newest=1', line)

    def test_single_unranged_box_does_not_latch_but_second_nearby_frame_does(self):
        _, node = make_node(lidar_assist=False)
        node.gate.accept(0.0, 0.0, 1.0)
        node.gate.accept(1.0, 0.0, 1.0)
        node.last_camera_fix = 1.0
        node.last_target = (320, 240, 4, 1.0)
        box = (1.1, math.radians(-20.8), math.inf)
        node.rejected_camera_boxes = [box]
        self.assertIsNone(node._rejected_box_conflicts(1.4, math.radians(47.1), lidar_range=0.95))
        node.rejected_camera_boxes.append((1.3, math.radians(-20.0), 0.9))
        self.assertIsNotNone(node._rejected_box_conflicts(1.4, math.radians(47.1), lidar_range=0.95))

    def test_rejected_opposite_box_without_lidar_range_blocks_edge_track(self):
        _, node = make_node(box_range_from_scan=True)
        node.gate.accept(0.0, 0.0, 0.95)
        node.gate.accept(1.2, 0.0, 0.95)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(3), 0.95, 1.2
        node.last_target = (320, 240, 4, 0.95)
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(3)
        b = math.radians(-20)
        node.gate.ambiguous_until = 1.5
        node.scan_points = []
        node.scan_time = 1.3
        node.buf_lidar.append((1.3, [0.95]))
        cx = int(round(320 - 320 / math.tan(math.radians(35)) * math.tan(b)))
        node.try_sync_from_yolo(1.3, cx, 240, 4)
        self.assertEqual(node.last_camera_fix, 1.2)
        self.assertEqual(node.rejected_camera_boxes[0][2], math.inf)
        node.gate.bearing, node.gate.t = math.radians(31), 1.4
        node.now_sec = lambda: 1.8
        node.scan_points = [(math.radians(deg), 0.95) for deg in range(42, 56)]
        node.scan_time = 1.8
        before = len(node.published)
        # precondition for the memory rule: the jump from the last camera fix is over lidar_conflict_sep_deg, so
        # the round-10 last-fix guard would refuse it; that guard is tested on its own
        node.lidar_last_fix_guard = False
        node.track_with_lidar()
        self.assertEqual(len(node.published), before + 1)
        self.assertFalse(node.camera_lidar_conflict)
        node.rejected_camera_boxes.append((1.75, b, math.inf))
        before = len(node.published)
        node.track_with_lidar()
        self.assertEqual(len(node.published), before)
        self.assertTrue(node.camera_lidar_conflict)

    def test_expired_rejected_box_no_longer_blocks_edge_track(self):
        _, node = make_node()
        node.gate.accept(0.0, 0.0, 0.95)
        node.gate.accept(1.2, 0.0, 0.95)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(3), 0.95, 1.2
        node.last_target = (320, 240, 4, 0.95)
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(3)
        node.rejected_camera_boxes = [(1.3, math.radians(-20), 0.95)]
        self.assertIsNotNone(node.last_camera_fix)
        self.assertGreater(7.0 - node.rejected_camera_boxes[0][0], node.lidar_max)
        self.assertIsNone(node._rejected_box_conflicts(7.0, math.radians(31)))
        self.assertEqual(node.rejected_camera_boxes, [])

    def test_box_just_inside_behind_limit_blocks(self):
        self._assert_opposite_box_blocks_edge_track(2.44)

    def _give_way_node(self, remembered=()):
        """Target at +15 deg / 1.4 m; someone at -8 deg / 0.5 m in the path (rejected, not the occluder)."""
        _, node = make_node()
        node.gate.accept(0.0, 0.0, 0.95)
        node.gate.accept(1.2, 0.0, 0.95)
        tb = math.radians(15)
        node.gate.bearing, node.gate.range, node.gate.t = tb, 1.4, 1.2
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        node.last_target = (int(round(self.W / 2.0 - f * math.tan(tb))), 240, 2, 1.4)
        node.last_camera_fix, node.last_camera_bearing = 1.2, tb
        node.rejected_camera_boxes = list(remembered)
        node.gate.ambiguous_until = 2.0
        b = math.radians(-8)
        node.scan_points = scan(person(0.5 * math.cos(b), 0.5 * math.sin(b)))
        node.scan_time = 1.3
        node.buf_lidar.append((1.3, [0.5]))
        before = len(node.published)
        node.try_sync_from_yolo(1.3, int(round(self.W / 2.0 - f * math.tan(b))), 240, 4)
        self.assertEqual(node.last_camera_fix, 1.2)  # rejected
        self.assertIsNotNone(node.path_block)
        self.assertEqual(node.path_block[0], 1.3)  # in the path and nearer than the target
        return node, before

    def test_give_way_is_suppressed_when_remembered_box_conflicts(self):
        # an earlier rejected box strictly opposite to the target's column (auditor P5): fail closed
        node, before = self._give_way_node(remembered=[(1.25, math.radians(-20), 0.9)])
        self.assertEqual(len(node.published), before)
        self.assertTrue(node.camera_lidar_conflict)

    def test_give_way_ignores_the_box_being_handled(self):
        # only the box in the path is remembered: give way as before (T18), no latch
        node, before = self._give_way_node()
        self.assertEqual(len(node.published), before + 1)
        self.assertLess(node.published[-1][2], 1.4)  # the give-way range, nearer than the target
        self.assertFalse(node.camera_lidar_conflict)

    def test_conflict_latch_transitions_are_logged_once(self):
        _, node = make_node()
        node._set_camera_lidar_conflict(True, 'edge', math.radians(20), 0.9, math.radians(30))
        node._set_camera_lidar_conflict(True, 'edge', math.radians(20), 0.9, math.radians(30))
        node._set_camera_lidar_conflict(False)
        node._set_camera_lidar_conflict(False)
        lines = [line for line in node.logs if line.startswith('[CONFLICT]')]
        self.assertEqual([line.split()[1] for line in lines], ['on', 'off'])
        self.assertIn('reason=edge', lines[0])
        self.assertIn('box_bearing=', lines[0])
        self.assertIn('box_range=', lines[0])
        self.assertIn('lidar_bearing=', lines[0])

    def test_assist_distance_rejection_does_not_latch_conflict(self):
        m, node = make_node(lidar_assist=True, lidar_assist_dist_m=0.35,
                            lidar_assist_speed_mps=10.0)
        node.gate.accept(0.0, 0.0, 0.9)
        node.gate.accept(1.2, 0.0, 0.9)
        node.last_target = (320, 240, 4, 0.9)
        node.last_camera_fix, node.last_camera_bearing = 1.2, 0.0
        node.rejected_camera_boxes = [(1.25, math.radians(-20), 0.9)]
        node.now_sec = lambda: 1.3
        node.scan_points = scan(person(1.25 * math.cos(math.radians(20)),
                                       1.25 * math.sin(math.radians(20))))
        node.scan_time = 1.3
        node.assist_scan_time = None
        predicted, pr = node.gate._predict(1.3)
        self.assertTrue(abs(1.3 - node.scan_time) <= node.scan_max_age)
        candidate = m.lidar_track(node.scan_points, predicted, pr,
                                  math.atan2(node.assist_dist, max(pr, 0.3)),
                                  node.assist_dist, width_m=(0.05, 0.8))
        self.assertIsNotNone(candidate)  # eligible cluster; the assist's Euclidean distance filter rejects it
        self.assertIsNone(node.assist_with_lidar())
        self.assertFalse(node.camera_lidar_conflict)

    def test_assist_updates_gate_then_track_latches_distant_remembered_box(self):
        _, node = make_node(lidar_assist=True)
        node.gate.accept(0.0, 0.0, 0.9)
        node.gate.accept(1.2, 0.0, 0.9)
        node.gate.bearing = math.radians(-10.0)
        node.gate.range = 0.9  # this frame the box range (1.67 m) disagrees with the prediction: rejected
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.gate.t = 1.2
        node.last_target = (320, 240, 4, 1.67)
        node.last_camera_fix = 1.2
        node.last_camera_bearing = math.radians(3.0)
        node.recent_ranges = [(1.2, 1.67)]
        b = math.radians(-7.1)
        node.scan_points = scan(person(1.67 * math.cos(b), 1.67 * math.sin(b)))
        node.scan_time = 1.3
        node.buf_lidar.clear()
        node.buf_lidar.append((1.3, [1.67]))
        cx = int(round(self.W / 2.0 - (self.W / 2.0 / math.tan(math.radians(self.HFOV) / 2.0))
                       * math.tan(b)))
        node.gate.ambiguous_until = 1.35  # plain gate for this frame, as in the bag; over before the assist
        node.try_sync_from_yolo(1.3, cx, 240, 4)
        self.assertEqual(node.last_camera_fix, 1.2)  # rejected
        self.assertFalse(node.camera_lidar_conflict)
        self.assertEqual(len(node.rejected_camera_boxes), 1)
        # The eligible assist cluster is at -12.7 deg, only 5.6 deg from the box: assist updates the gate.
        node.gate.range, node.gate.t = 1.67, 1.3  # the prediction is back on the person
        node.scan_points = scan(person(1.67 * math.cos(math.radians(-12.7)),
                                       1.67 * math.sin(math.radians(-12.7))))
        node.scan_time = 1.5
        node.now_sec = lambda: 1.5
        node.assist_scan_time = None
        predicted, pr = node.gate._predict(1.5)
        self.assertTrue(abs(1.5 - node.scan_time) <= node.scan_max_age)
        assist_candidate = _load().lidar_track(node.scan_points, predicted, pr,
                                               math.atan2(node.assist_dist, max(pr, 0.3)),
                                               node.assist_dist, width_m=(0.05, 0.8))
        self.assertIsNotNone(assist_candidate)
        before = (node.gate.bearing, node.gate.t)
        self.assertIsNotNone(node.assist_with_lidar())
        self.assertNotEqual((node.gate.bearing, node.gate.t), before)
        self.assertFalse(node.camera_lidar_conflict)

        # A later edge track far from the remembered box (-45 deg, about 1.1 m away 0.3 s later: faster than
        # anyone walks, with the turn allowance) is still blocked.
        node.gate.bearing, node.gate.t = math.radians(-45), 1.5
        node.now_sec = lambda: 1.6
        node.scan_points = [(math.radians(deg), 1.67) for deg in range(-52, -38)]
        node.scan_time = 1.6
        predicted, pr = node.gate._predict(1.6)
        self.assertGreaterEqual(abs(predicted), node.edge_rad)
        self.assertLessEqual(abs(1.6 - node.scan_time), node.scan_max_age)
        self.assertGreaterEqual(1.6 - node.last_camera_fix, node.lidar_after)
        self.assertIsNotNone(_load().lidar_track(node.scan_points, predicted, pr, math.radians(25), 0.5))
        before_published = len(node.published)
        node.track_with_lidar()
        self.assertEqual(len(node.published), before_published)
        self.assertTrue(node.camera_lidar_conflict)

    def test_distant_remembered_box_does_not_latch_assist_but_blocks_track(self):
        _, node = make_node(lidar_assist=True)
        node.gate.accept(0.0, math.radians(3), 1.0)
        node.gate.accept(1.2, math.radians(3), 1.0)
        node.gate.bearing, node.gate.range, node.gate.t = math.radians(18), 1.0, 1.2
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.last_target = (320, 240, 4, 1.0)
        node.last_camera_fix, node.last_camera_bearing = 1.2, math.radians(3)
        node.rejected_camera_boxes = [(1.25, math.radians(-7), 1.0)]
        assist_bearing = math.radians(20)
        node.scan_points = scan(person(math.cos(assist_bearing), math.sin(assist_bearing)))
        node.scan_time = 1.5
        node.now_sec = lambda: 1.5
        predicted, pr = node.gate._predict(1.5)
        candidate = _load().lidar_track(node.scan_points, predicted, pr,
                                        math.atan2(node.assist_dist, max(pr, 0.3)),
                                        node.assist_dist, width_m=(0.05, 0.8))
        self.assertIsNotNone(candidate)
        self.assertGreater(abs(candidate[0] - node.rejected_camera_boxes[0][1]), node.lidar_conflict_sep)
        # round 8: the assist does not drag the gate onto a cluster the newest box contradicts, and it does
        # not latch either (availability; the track check below still refuses to publish)
        before = (node.gate.bearing, node.gate.t)
        self.assertIsNone(node.assist_with_lidar())
        self.assertEqual((node.gate.bearing, node.gate.t), before)
        self.assertFalse(node.camera_lidar_conflict)

        edge_bearing = math.radians(31)
        node.gate.bearing, node.gate.t = edge_bearing, 1.6
        # The evidence is recent enough that this geometry cannot be explained by walking.
        node.rejected_camera_boxes[0] = (1.75, node.rejected_camera_boxes[0][1],
                                         node.rejected_camera_boxes[0][2])
        node.now_sec = lambda: 1.8
        node.scan_points = [(math.radians(deg), 1.0) for deg in range(24, 38)]
        node.scan_time = 1.8
        predicted, pr = node.gate._predict(1.8)
        self.assertGreaterEqual(abs(predicted), node.edge_rad)
        self.assertLessEqual(abs(1.8 - node.scan_time), node.scan_max_age)
        self.assertIsNotNone(_load().lidar_track(node.scan_points, predicted, pr, math.radians(25), 0.5))
        before_published = len(node.published)
        node.track_with_lidar()
        self.assertEqual(len(node.published), before_published)
        self.assertTrue(node.camera_lidar_conflict)

    def test_camera_lidar_conflict_stops_edge_track_publication(self):
        _, node = make_node()
        camera_bearing = math.radians(30.0)
        self.assertTrue(node.gate.accept(0.0, 0.0, 0.85, (110, 165)))  # lock-on is only within +-15 deg
        node.last_target = (320, 240, 4, 0.85)
        node.last_camera_fix = 0.0
        node.last_camera_bearing = camera_bearing
        node.recent_ranges = [(0.0, 0.85)]
        # The same fresh static cluster is trackable after the camera timeout and maps to the image edge.
        node.scan_points = [(math.radians(b), 1.0) for b in range(44, 57)]  # 1 deg apart: one 0.2 m cluster
        node.scan_time = 0.4
        node.now_sec = lambda: 0.4
        node.gate.accept_lidar(0.1, math.radians(25.0), 1.0)
        node.gate.accept_lidar(0.2, math.radians(35.0), 1.0)
        predicted_bearing, predicted_range = node.gate._predict(0.4)
        self.assertGreaterEqual(abs(predicted_bearing), node.edge_rad)
        self.assertTrue(node.scan_time is not None and abs(0.4 - node.scan_time) <= node.scan_max_age)
        self.assertGreaterEqual(1.0, max(predicted_range, 0.85) - 0.2)
        clusters = _load().lidar_clusters(node.scan_points)
        self.assertTrue(any(0.15 <= width <= 0.8 and abs(b - predicted_bearing) <= math.radians(25.0)
                            and abs(r - predicted_range) <= 0.5
                            for b, r, width in clusters), clusters)
        # precondition for the memory rule: the jump from the last camera fix is over lidar_conflict_sep_deg, so
        # the round-10 last-fix guard would refuse it; that guard is tested on its own
        node.lidar_last_fix_guard = False
        node.track_with_lidar()
        self.assertTrue(node.published, 'edge-track precondition should publish before the conflict latch')
        self.assertEqual(node.published[-1][0], 0.0)  # +35 deg is clamped to the left image edge
        node.published.clear()
        # Set the latch through the rejected camera path (opposite side of the predicted edge track).
        node.gate.bearing = math.radians(35.0)
        node.gate.range = 1.0
        node.gate.bearing_rate = 0.0
        node.gate.range_rate = 0.0
        node.gate.t = 0.3
        # the target's own scan returns at the box bearing, so the box has a finite range and reaches the gate
        node.scan_points = scan(person(0.8 * math.cos(math.radians(-30.5)), 0.8 * math.sin(math.radians(-30.5))))
        node.scan_time = 0.4
        node.buf_lidar.clear()
        node.buf_lidar.extend([(0.4, [0.8])])
        cx = int(round(self.W / 2.0 - (self.W / 2.0 / math.tan(math.radians(self.HFOV) / 2.0))
                       * math.tan(math.radians(-30.5))))
        node.try_sync_from_yolo(0.4, cx, 240, 4)
        self.assertTrue(node.camera_lidar_conflict)
        node.published.clear()
        node.track_with_lidar()
        self.assertEqual(node.published, [])

    def test_unlocked_rejection_does_not_predict_without_a_gate_time(self):
        for t in (0.0, 6.0):
            _, node = make_node()
            if t:
                node.gate.accept(t - 6.0, 0.0, 0.8)
                node.gate.accept(t - 5.9, 0.0, 0.8)
            node.scan_points = scan(person(1.3, 0.0))
            node.scan_time = t
            node.buf_lidar.clear()
            node.buf_lidar.extend([(t, [1.3])])
            node.try_sync_from_yolo(t, self.W // 2, 240, 4)
            self.assertFalse(node.gate.locked)

    def test_rejection_after_an_unlock_with_a_recent_camera_fix_does_not_raise(self):
        # lidar_track_max_s longer than unlock_after_s: the box memory must not ask an unlocked gate
        _, node = make_node(lidar_track_max_s=8.0)
        node.gate.accept(0.0, 0.0, 0.8)
        node.gate.accept(0.1, 0.0, 0.8)
        node.last_camera_fix = 0.1
        node.scan_points = scan(person(1.3, 0.0))
        node.scan_time = 6.0
        node.buf_lidar.clear()
        node.buf_lidar.extend([(6.0, [1.3])])
        self.assertLessEqual(6.0 - node.last_camera_fix, node.lidar_max)
        node.try_sync_from_yolo(6.0, self.W // 2, 240, 4)  # 1.3 m: outside the lock window, rejected
        self.assertFalse(node.gate.locked)
        self.assertEqual(node.rejected_camera_boxes, [])

    def test_latched_give_way_publishes_nothing(self):
        _, node = make_node()
        node.gate.accept(0.0, 0.0, 0.8)
        node.gate.accept(0.1, 0.0, 0.8)
        node.last_target = (int(round(self.W / 2.0 - (self.W / 2.0 / math.tan(math.radians(35.0)))
                                      * math.tan(math.radians(23.0)))), 240, 1, 1.4)
        node.last_camera_bearing = math.radians(23.0)
        node.gate.bearing = math.radians(35.0)
        node.gate.range = 1.4
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.gate.t = 0.9
        node.camera_lidar_conflict = True
        node.scan_points = scan(person(1.0, 0.0), person(1.4 * math.cos(math.radians(35.0)),
                                                          1.4 * math.sin(math.radians(35.0))))
        node.scan_time = 1.0
        node.buf_lidar.clear()
        node.buf_lidar.extend([(1.0, [1.0])])
        node.try_sync_from_yolo(1.0, self.W // 2, 240, 4)
        self.assertEqual(node.published, [])
        self.assertIsNotNone(node.path_block)  # the person in the way is still remembered for after the latch
        self.assertEqual(node.path_block[0], 1.0)

    def test_assist_does_not_refresh_gate_while_conflict_is_latched(self):
        def ready_node():
            # locked, past the 1 s lock-on ambiguity window, last camera fix 0.3 s ago, and a fresh scan with
            # the target's own cluster slightly ahead of the prediction: the assist would move the track
            _, node = make_node(lidar_assist=True)
            self.assertTrue(node.gate.accept(0.0, 0.0, 0.8))
            self.assertTrue(node.gate.accept(1.2, 0.0, 0.8))
            node.last_camera_fix = 1.2
            node.last_camera_bearing = 0.0
            node.last_target = (320, 240, 4, 0.8)
            node.scan_points = scan(person(0.85, 0.05))
            node.scan_time = 1.5
            node.now_sec = lambda: 1.5
            self.assertGreaterEqual(1.5, node.gate.ambiguous_until)
            return node

        free = ready_node()
        before = (free.gate.bearing, free.gate.t)
        self.assertIsNotNone(free.assist_with_lidar())  # precondition: without the latch the assist acts
        self.assertNotEqual((free.gate.bearing, free.gate.t), before)

        latched = ready_node()
        latched.camera_lidar_conflict = True
        before = (latched.gate.bearing, latched.gate.t)
        self.assertIsNone(latched.assist_with_lidar())
        self.assertEqual((latched.gate.bearing, latched.gate.t), before)

    def test_camera_box_inside_image_beyond_edge_latches(self):
        _, node = make_node()
        node.gate.accept(0.0, 0.0, 0.8)
        node.gate.accept(0.1, 0.0, 0.8)
        node.gate.bearing = math.radians(32.0)
        node.gate.range = 1.0
        node.gate.bearing_rate = node.gate.range_rate = 0.0
        node.gate.t = 0.4
        bearing = math.radians(-30.5)
        node.scan_points = scan(person(0.8 * math.cos(bearing), 0.8 * math.sin(bearing)))  # returns at the box
        node.scan_time = 0.5
        node.buf_lidar.clear()
        node.buf_lidar.extend([(0.5, [0.8])])
        cx = int(round(self.W / 2.0 - (self.W / 2.0 / math.tan(math.radians(self.HFOV) / 2.0))
                       * math.tan(bearing)))
        node.try_sync_from_yolo(0.5, cx, 240, 4)
        self.assertGreater(abs(bearing), node.edge_rad)
        self.assertLess(abs(bearing), math.radians(node.camera_hfov_deg / 2.0))
        self.assertTrue(node.camera_lidar_conflict)

    def frame(self, node, t, people):
        """One camera frame: a fresh scan of everyone, then one box per visible person, in list order."""
        node.scan_points = scan(*(person(x, y) for x, y in people))
        node.scan_time = t
        node.buf_lidar.clear()
        node.buf_lidar.append((t, [1.0]))
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        out = []
        for k, (x, y) in enumerate(people):
            n = len(node.published)
            cx = int(round(self.W / 2.0 - f * math.tan(math.atan2(y, x))))
            node.try_sync_from_yolo(t + 0.001 * k, cx, 240, 4)
            out.append(len(node.published) > n)
        return out

    def lock(self, node, target=(1.0, 0.0), until=2.0):
        t = 0.0
        while t < until:
            self.assertEqual(self.frame(node, t, [target]), [True])
            t += 0.1
        return t

    def test_a_target_covered_from_the_lidar_keeps_its_predicted_range(self):
        # blind_corner: someone the camera does not detect stands between the robot and the target at the
        # target's bearing; the box range was theirs (0.3 m), and the follower stopped as if at the target
        m, node = make_node()
        t = self.lock(node, target=(1.0, 0.0))
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        node.scan_points = scan(person(1.0, 0.0), person(0.5, 0.02))
        node.scan_time = t
        node.buf_lidar.clear()
        node.buf_lidar.append((t, [1.0]))
        n = len(node.published)
        node.try_sync_from_yolo(t, int(round(self.W / 2.0)), 240, 4)
        self.assertGreater(len(node.published), n)
        self.assertGreater(node.published[-1][2], 0.7)  # the target's range, not the near person's

    def test_a_stranger_stepping_out_beside_the_target_is_not_taken(self):
        """Same clothes, 0.40 m to the right; the stranger's box comes first in the frame."""
        m, node = make_node()
        t = self.lock(node)
        for _ in range(5):
            stranger, target = self.frame(node, t, [(1.05, -0.40), (1.0, 0.0)])
            self.assertFalse(stranger)
            self.assertTrue(target)
            t += 0.1

    def test_a_stranger_is_not_taken_when_the_targets_box_is_missed(self):
        """The camera misses the target in the frame the stranger appears; the scan still has both."""
        m, node = make_node()
        t = self.lock(node)
        node.scan_points = scan(person(1.05, -0.40), person(1.0, 0.0))
        node.scan_time = t
        node.buf_lidar.clear()
        node.buf_lidar.append((t, [1.0]))
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        n = len(node.published)
        node.try_sync_from_yolo(t, int(round(self.W / 2.0 - f * math.tan(math.atan2(-0.40, 1.05)))), 240, 4)
        self.assertEqual(len(node.published), n)

    def test_the_target_alone_still_gets_the_wider_gate(self):
        """The traced side_step: the target alone steps 0.25 m sideways between two frames at 0.7 m."""
        m, node = make_node()
        t = self.lock(node, target=(0.9, 0.0))
        self.assertEqual(self.frame(node, t, [(0.9, -0.25)]), [True])

    def test_center_camera_conflict_latches_lidar_track_until_accepted_camera_fix(self):
        m, node = make_node()
        t = self.lock(node, target=(0.9, 0.0))
        # LiDAR-only updates pull the locked track onto a static left-side cluster, beyond the image edge.
        cluster_bearing = math.radians(35.0)
        edge_camera_bearing = math.radians(30.0)
        node.gate.bearing = edge_camera_bearing
        node.gate.bearing_rate = 0.0
        node.gate.accept_lidar(t + 0.1, cluster_bearing, 0.9)
        node.gate.accept_lidar(t + 0.2, cluster_bearing, 0.9)
        node.last_camera_fix = t
        node.last_camera_bearing = edge_camera_bearing
        node.now_sec = lambda: t + 0.4
        node.scan_points = [(0.0, 0.9)] + [
            (math.radians(b), 0.9) for b in range(29, 42)]
        node.scan_time = t + 0.4
        predicted_bearing, predicted_range = node.gate._predict(t + 0.4)
        self.assertGreaterEqual(abs(node.last_camera_bearing), node.edge_rad)
        self.assertGreaterEqual(abs(predicted_bearing), node.edge_rad)
        self.assertTrue(abs((t + 0.4) - node.scan_time) <= node.scan_max_age)
        self.assertGreaterEqual(0.9, max(predicted_range, 0.9) - 0.2)
        clusters = m.lidar_clusters(node.scan_points)
        self.assertTrue(any(0.15 <= width <= 0.8 and abs(b - predicted_bearing) <= math.radians(25.0)
                            and abs(r - predicted_range) <= 0.5
                            for b, r, width in clusters), clusters)
        before = len(node.published)
        node.track_with_lidar()
        self.assertGreater(len(node.published), before)
        self.assertEqual(node.published[-1][0], 0.0)  # +35 deg is clamped to the left image edge

        # A centre box is rejected by the gate and must latch the disagreement.
        node.scan_points = [(0.0, 0.9)] + [
            (math.radians(b), 0.9) for b in range(29, 42)]
        node.scan_time = t + 0.5
        node.buf_lidar.clear()
        node.buf_lidar.append((t + 0.5, [0.9]))
        before = len(node.published)
        node.try_sync_from_yolo(t + 0.5, self.W // 2, 240, 4)
        self.assertTrue(node.camera_lidar_conflict)
        node.now_sec = lambda: t + 0.6
        node.scan_time = t + 0.6
        node.track_with_lidar()
        self.assertEqual(len(node.published), before)

        # A box at the tracked bearing is accepted and clears the latch.
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        cx = int(round(self.W / 2.0 - f * math.tan(cluster_bearing)))
        node.scan_time = t + 0.7
        node.buf_lidar.clear()
        node.buf_lidar.append((t + 0.7, [0.9]))
        node.try_sync_from_yolo(t + 0.7, cx, 240, 4)
        self.assertFalse(node.camera_lidar_conflict)

    def test_the_scan_check_can_be_turned_off(self):
        m, node = make_node(crowd_from_scan=False)
        t = self.lock(node)
        stranger, _ = self.frame(node, t, [(1.05, -0.40), (1.0, 0.0)])
        self.assertTrue(stranger)  # the gap integration found, as it was

    def test_a_post_near_the_target_leaves_the_wider_gate(self):
        """Twin side_step with realism: a post 0.9 m from where the target steps (T15 follow-up run)."""
        m, node = make_node()
        t = self.lock(node, target=(0.9, 0.0))
        node.scan_points = scan(person(0.9, -0.25), person(1.3, 0.75, radius=0.06))
        node.scan_time = t
        node.buf_lidar.clear()
        node.buf_lidar.append((t, [1.0]))
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        n = len(node.published)
        node.try_sync_from_yolo(t, int(round(self.W / 2.0 - f * math.tan(math.atan2(-0.25, 0.9)))), 240, 4)
        self.assertEqual(len(node.published), n + 1)

    def test_a_false_box_away_from_the_target_leaves_the_wider_gate(self):
        """Twin side_step with realism: a spurious box on a post must not make the target's own returns a crowd."""
        m, node = make_node()
        t = self.lock(node, target=(0.9, 0.0))
        node.scan_points = scan(person(0.9, 0.0), person(1.5, -0.9, radius=0.06))
        node.scan_time = t
        node.buf_lidar.clear()
        node.buf_lidar.append((t, [1.0]))
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        node.try_sync_from_yolo(t, int(round(self.W / 2.0 - f * math.tan(math.atan2(-0.9, 1.5)))), 240, 4)
        self.assertEqual(self.frame(node, t + 0.1, [(0.9, -0.25)]), [True])

    def test_a_late_box_on_the_target_stepping_aside_is_not_a_crowd(self):
        """Twin realism: the box is 0.15 s behind the scan, so it lags the target's own returns by 0.3 m."""
        m, _ = make_node()
        target_now = person(1.0, -0.30)
        self.assertFalse(m.scan_crowded(scan(target_now), 0.0, 0.8, 0.0, 0.8, 0.5))
        self.assertTrue(m.scan_crowded(scan(target_now, person(1.05, 0.12)), 0.0, 0.8, 0.0, 0.8, 0.5))

    def stale_frame(self, node, t, scan_time, people=((1.05, -0.40), (1.0, 0.0))):
        """One frame with no fresh scan: the scan is old, missing or dated ahead, the sector ranges are current."""
        node.scan_points = scan(*(person(x, y) for x, y in people))
        node.scan_time = scan_time
        node.lidar_angles = [math.atan2(y, x) for x, y in people]
        node.buf_lidar.clear()
        node.buf_lidar.append((t, [math.hypot(x, y) - 0.2 for x, y in people]))
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        out = []
        for k, (x, y) in enumerate(people):
            n = len(node.published)
            node.try_sync_from_yolo(t + 0.001 * k, int(round(self.W / 2.0 - f * math.tan(math.atan2(y, x)))), 240, 4)
            out.append(len(node.published) > n)
        return out

    def test_without_a_fresh_scan_the_stranger_is_not_taken(self):
        """Codex (T15): stale, missing or future-dated scan; the stranger's box first, sector ranges current."""
        for label, age in (('stale', -0.5), ('missing', None), ('future', 0.5)):
            with self.subTest(scan=label):
                m, node = make_node()
                t = self.lock(node)
                stranger, target = self.stale_frame(node, t, None if age is None else t + age)
                self.assertFalse(stranger)
                self.assertTrue(target)

    def test_without_a_fresh_scan_the_check_off_keeps_the_round_2_behaviour(self):
        m, node = make_node(crowd_from_scan=False)
        t = self.lock(node)
        stranger, _ = self.stale_frame(node, t, t - 0.5)
        self.assertTrue(stranger)

    def test_the_wider_gate_returns_with_a_fresh_scan_of_the_target_alone(self):
        m, node = make_node()
        t = self.lock(node, target=(0.9, 0.0))
        for _ in range(3):  # the LiDAR stalls for a few frames with the target alone
            self.assertEqual(self.stale_frame(node, t, t - 0.5, people=((0.9, 0.0),)), [True])
            t += 0.1
        node.lidar_angles = [0.0]
        t += 1.0  # past ambiguity_window_s
        self.assertEqual(self.frame(node, t, [(0.9, 0.0)]), [True])
        self.assertEqual(self.frame(node, t + 0.1, [(0.9, -0.25)]), [True])  # the side step needs the wider gate

    def test_crowd_changes_are_logged_once_each(self):
        """Robot day E4b reads these lines: on with a reason when the plain gate is forced, off when it ends."""
        m, node = make_node()
        t = self.lock(node)
        t += 1.0  # past the lock-on window
        self.frame(node, t, [(1.0, 0.0)])
        for k in range(3):
            self.frame(node, t + 0.1 * (k + 1), [(1.05, -0.40), (1.0, 0.0)])
        self.frame(node, t + 2.0, [(1.0, 0.0)])
        crowd = [line for line in node.logs if line.startswith('[CROWD]')]
        self.assertEqual([line.split()[1] for line in crowd], ['on', 'off', 'on', 'off'])
        self.assertIn('reason=scan', crowd[2])

    def test_giving_way_holds_at_the_follow_distance_instead_of_backing_off(self):
        # pass_by s0 on 5cfb21b: a worker's box 0.57 m out in the path published the target at 0.17 m and the
        # controller reversed at 0.5 m/s
        m, node = make_node()
        t = self.lock(node, target=(1.0, 0.0))
        t += 1.0
        for k in range(10):
            self.frame(node, t + 0.1 * k, [(1.0 + 0.05 * k, 0.0)])
        t += 1.0
        self.frame(node, t, [(0.57, 0.15), (1.5, 0.0)])
        self.assertGreaterEqual(min(p[2] for p in node.published[-2:]), 0.5)

    def test_without_the_obstacle_stop_the_near_range_holds_the_robot_off(self):
        # T18 re-review (Codex 2026-11-01 07:49, item 2): the occlusion range and the give-way floor rely on the
        # LiDAR stop; with obstacle_stop false they are off and the near person's range is published again
        m, node = make_node(obstacle_stop=False)
        self.assertEqual((node.occl_gap, node.path_floor), (0.0, 0.0))
        t = self.lock(node, target=(1.0, 0.0))
        node.scan_points = scan(person(1.0, 0.0), person(0.5, 0.02))
        node.scan_time = t
        node.buf_lidar.clear()
        node.buf_lidar.append((t, [1.0]))
        node.try_sync_from_yolo(t, int(round(self.W / 2.0)), 240, 4)
        self.assertLess(node.published[-1][2], 0.5)  # the covering person's range, as before the LiDAR stop
        m, node = make_node()
        self.assertEqual((node.occl_gap, node.path_floor), (0.4, 0.5))

    def test_a_crop_row_beside_the_target_does_not_count_as_a_person(self):
        m, _ = make_node()
        # plants 0.1 m apart, 0.45 m right: inside the 0.5 m radius, so only the 1.5 m width rule leaves it out
        row = [p for k in range(40) for p in person(0.1 * k, -0.45, radius=0.05)]
        self.assertFalse(m.scan_crowded(scan(row, person(1.0, 0.0)), 0.0, 0.8, 0.0, 0.8, 0.5))
        self.assertTrue(m.scan_crowded(scan(row, person(1.0, 0.0)), 0.0, 0.8, 0.0, 0.8, 0.5, max_width_m=100.0))
        self.assertTrue(m.scan_crowded(scan(person(1.05, -0.40), person(1.0, 0.0)), 0.0, 0.8, 0.0, 0.8, 0.5))


if __name__ == "__main__":
    unittest.main()


class LidarAssistTest(unittest.TestCase):
    """The target's own LiDAR cluster moves the track between camera frames (twin side_step failures)."""
    W, HFOV = WalkUpTest.W, WalkUpTest.HFOV
    frame, lock = WalkUpTest.frame, WalkUpTest.lock

    def scan_at(self, node, t, people):
        node.scan_points = scan(*(person(x, y) for x, y in people))
        node.scan_time = t
        node.now_sec = lambda: t
        node.on_track_timer()

    def box(self, node, t, x, y):
        f = (self.W / 2.0) / math.tan(math.radians(self.HFOV) / 2.0)
        node.scan_time = t
        node.buf_lidar.clear()
        node.buf_lidar.append((t, [1.0]))
        n = len(node.published)
        node.try_sync_from_yolo(t, int(round(self.W / 2.0 - f * math.tan(math.atan2(y, x)))), 240, 4)
        return len(node.published) > n

    def test_a_nearer_person_at_the_edge_is_not_taken_as_the_target(self):
        # blind_corner s4 on bddf0ba: the target left the image past someone standing nearer; the LiDAR
        # track took that person, the gate followed them and the camera's target was refused for 4 s
        m, node = make_node()
        t = self.lock(node, target=(0.9, 0.0))
        node.scan_points = scan(person(0.9, -0.33))
        self.assertTrue(self.box(node, t, 0.9, -0.33))
        before = len(node.published)
        for k in range(1, 5):  # the target is hidden behind the nearer person
            self.scan_at(node, t + 0.1 * k, [(0.45, -0.25)])
        for k in range(5, 9):  # then comes out beyond them, still out of the image
            self.scan_at(node, t + 0.1 * k, [(0.45, -0.25), (0.55, -0.85)])
        out = node.published[before:]
        self.assertEqual([p for p in out if p[2] < 0.7], [])
        self.assertTrue(any(p[0] == node.image_width - 1 and p[2] > 0.7 for p in out))  # turned towards it

    def test_a_target_that_walks_behind_someone_and_out_of_view_is_followed_with_the_lidar(self):
        # blind_corner s2 on 1ba6ff8: last seen at 11 deg, then covered by the bystander, then out on the far
        # side beyond the image; it was never last seen near the edge, so nothing was published for 6 s
        m, node = make_node()
        t = self.lock(node, target=(1.0, 0.0))
        node.scan_points = scan(person(1.0, 0.2))
        self.assertTrue(self.box(node, t, 1.0, 0.2))
        before = len(node.published)
        for k in range(1, 4):  # covered
            self.scan_at(node, t + 0.1 * k, [(0.6, 0.12), (1.0, 0.2 + 0.03 * k)])
        for k in range(4, 9):  # out beyond the bystander, outside the image; the robot creeping on, the
            # bystander no longer covers the bearing the target was last seen at (blind_corner s3 on a30c90d)
            self.scan_at(node, t + 0.1 * k, [(0.55, 0.12 - 0.08 * k), (0.75, 0.4 + 0.12 * k)])
        out = node.published[before:]
        self.assertTrue(any(p[0] == 0 and p[2] > 0.8 for p in out))  # turned left, at the target's range
        self.assertEqual([p for p in out if p[2] < 0.7], [])

    def test_a_target_walking_away_out_of_view_is_found_again_further_out(self):
        # blind_corner s2 on 1b5dc92: unseen 1 s, the prediction held 0.95 m while the target walked on to 1.4 m,
        # outside the 0.5 m range window, and the LiDAR never found it
        m, node = make_node()
        t = self.lock(node, target=(0.9, 0.0))
        node.scan_points = scan(person(0.9, -0.33))
        self.assertTrue(self.box(node, t, 0.9, -0.33))
        before = len(node.published)
        for k in range(1, 6):  # nothing there for 0.5 s (behind something the scan does not show)
            self.scan_at(node, t + 0.1 * k, [])
        for k in range(6, 15):
            self.scan_at(node, t + 0.1 * k, [(0.7 + 0.1 * k, -1.2)])
        self.assertTrue(any(p[0] > node.image_width / 2 and p[2] > 1.3 for p in node.published[before:]))  # right, further out

    def test_a_covered_target_inside_the_image_is_given_at_its_own_column(self):
        # blind_corner s1 on e80a83d: found by the LiDAR at 6 deg behind the bystander and sent to the image
        # edge, the robot spun at full rate past it
        m, node = make_node()
        t = self.lock(node, target=(1.0, 0.0))
        node.scan_points = scan(person(1.0, 0.2))
        self.assertTrue(self.box(node, t, 1.0, 0.2))
        before = len(node.published)
        for k in range(1, 9):
            self.scan_at(node, t + 0.1 * k, [(0.6, 0.0), (1.0, 0.5)])
        out = node.published[before:]
        self.assertTrue(out)
        self.assertTrue(all(0 < p[0] < node.image_width / 2 for p in out))  # left of centre, not at the edge

    def test_a_box_range_shortened_by_someone_in_front_does_not_lower_the_floor(self):
        # blind_corner s0 on 47109fb: the last box read 0.50 m off the bystander's edge (target 0.78 m), and the
        # LiDAR track then took the bystander at 0.31 m
        m, node = make_node()
        t = self.lock(node, target=(0.9, 0.0))
        node.scan_points = scan(person(0.9, -0.33))
        self.assertTrue(self.box(node, t, 0.9, -0.33))
        node.scan_points = scan(person(0.9, -0.33), person(0.62, -0.42))  # someone stepping in front
        self.box(node, t + 0.05, 0.9, -0.33)
        before = len(node.published)
        for k in range(1, 9):
            self.scan_at(node, t + 0.05 + 0.1 * k, [(0.45, -0.45)])
        self.assertEqual([p for p in node.published[before:] if p[2] < 0.6], [])

    def side_step(self, **params):
        """The traced twin failure: the last box is at 20 deg, then the target steps out of the image."""
        m, node = make_node(**params)
        t = self.lock(node, target=(0.9, 0.0))
        node.scan_points = scan(person(0.9, -0.33))
        self.assertTrue(self.box(node, t, 0.9, -0.33))  # 20 deg: inside the image, not near its edge
        for k in range(1, 9):  # on to 45 deg and beyond, seen only by the LiDAR
            self.scan_at(node, t + 0.1 * k, [(0.9, -0.33 - 0.08 * k)])
        return [p for p in node.published if p[0] == node.image_width - 1]  # turn-right commands at the edge

    def test_a_target_stepping_out_of_view_is_followed_with_the_lidar(self):
        self.assertTrue(self.side_step())

    def test_a_passer_by_covering_the_target_does_not_move_the_track(self):
        # twin crossing run: someone walks between the robot and the target, so the LiDAR sees only them,
        # 0.3 m nearer than the target was 0.1 s before
        m, node = make_node()
        t = self.lock(node, target=(0.95, 0.0))
        before = (node.gate.bearing, node.gate.range)
        self.scan_at(node, t + 0.1, [(0.62, 0.05)])
        self.assertAlmostEqual(node.gate.bearing, before[0], places=6)
        self.assertAlmostEqual(node.gate.range, before[1], places=6)

    def test_no_assist_while_someone_was_just_near_the_target(self):
        # twin crossing s2: the crosser lent their range to the target's box, then walked off sideways; the
        # assist followed their cluster. After a crowd flag the camera decides alone for the window.
        m, node = make_node()
        t = self.lock(node, target=(0.95, 0.0))
        node.gate.note_crowded(t)
        before = (node.gate.bearing, node.gate.range)
        self.scan_at(node, t + 0.1, [(0.95, -0.06)])  # a cluster the assist would otherwise take
        self.assertAlmostEqual(node.gate.bearing, before[0], places=6)
        self.assertAlmostEqual(node.gate.range, before[1], places=6)

    def test_a_stranger_beside_the_target_does_not_move_the_track(self):
        m, node = make_node()
        t = self.lock(node)
        before = (node.gate.bearing, node.gate.range)
        self.scan_at(node, t + 0.1, [(1.0, 0.0), (1.05, -0.40)])
        self.assertAlmostEqual(node.gate.bearing, before[0], places=6)
        self.assertAlmostEqual(node.gate.range, before[1], places=6)

    def test_a_post_away_from_the_prediction_is_not_taken(self):
        m, node = make_node()
        t = self.lock(node)
        before = node.gate.bearing
        self.scan_at(node, t + 0.1, [(1.45, -0.3)])  # the target gone from the scan, a post 0.5 m off
        self.assertAlmostEqual(node.gate.bearing, before, places=6)

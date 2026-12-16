IMPORTANT, tooling:
- Edit files ONLY with the apply_patch tool. Never write or rewrite a file through PowerShell.
- Do not run Python.
- Keep each file's existing line endings (`tests/test_walk_up.py` and `logs/codex.md` are CRLF).
- Re-read the changed regions after editing.
- Leave changes uncommitted.
- No push, no PR edits, no integration files, no robot.
- In tests, never pass floats to `range()`: build bearings as `base + k for k in range(...)`.
- Keep existing positional call sites valid.

Codex, this is round 14 on T22. The branch is `codex/robot/t22-edge-track`, clean at 4e17875 (round 13).
`scripts/check.py` passes 319/319. The scope is one condition. Keep the change small.

## Why
`try_sync_from_yolo` latches `camera_lidar_conflict` with reason `edge` on ONE rejected in-image box across centre
from a track beyond the edge. In the CI twin on 4e17875, `blind_corner` seed 2:
- The robot was turning towards the real target (true 51-56 deg, 1.1 m), following it with the LiDAR.
- One false detection appeared at -21.7 deg with a range of 7.13 m (whatever the LiDAR saw behind it).
- The latch stopped the robot, and the target was lost.

The memory check already has a rule for this. A rejected box farther than the predicted range +
`lidar_conflict_behind_m` (1.5 m) is remembered with range `inf`, and `_rejected_box_conflicts` uses such a box
only when another rejected box within `lidar_conflict_confirm_s` (0.5 s) and `lidar_conflict_sep_deg` (20 deg)
confirms it. The edge latch skips that rule. Make it use the same one.

A far box must NOT be ignored outright. When the LiDAR looks past the real person, the real person's box has a far
range in frame after frame, and the latch must still come, one confirming frame later.

## Change (`ros2_yolo_ws/scripts/Image/sync_fusion_node.py`)
1. Move the `confirmed` expression of `_rejected_box_conflicts` into a method, for example
   `_rejected_box_confirmed(t_box, box_bearing)`, and call it there. Its behaviour must not change.
2. In `try_sync_from_yolo`, where `camera_lidar_conflict(...)` is true:
   - `dist <= pr + self.lidar_conflict_behind`: latch at once, as now. Use `pr` from the same `_predict(ty)` as `pb`.
   - farther, and the box was appended to `rejected_camera_boxes` in this call: latch only if
     `_rejected_box_confirmed(ty, bearing)`.
   - farther, and the box was not appended (no camera fix yet, or one older than `lidar_track_max_s`): latch at
     once, as now. It could never be confirmed, so fail closed.
   - A far box that does not latch logs `[CONFLICT] far-box waiting box_bearing=..deg box_range=..m
     predicted_range=..m`, once per camera fix. No other effect: it does not move the gate and does not publish.
3. Boxes of the same camera frame (same `ty`) never confirm each other. That is how `confirmed` works now
   (`other_t != t_box`). Keep it.
4. Nothing else changes: no new parameter, the memory-track latch, the give-way path, the release on an accepted
   camera fix, rounds 3-13.

## Tests (`tests/test_walk_up.py`)
Drive them through `try_sync_from_yolo` and `track_with_lidar`. Fixture facts that broke earlier rounds:
- the gate only locks at a range of 0.5-1.0 m and a bearing within 15 deg, so lock it there first, then move its
  prediction;
- a cluster must be at least 0.15 m wide for `track_with_lidar`;
- `person()` returns its front 0.2 m nearer than its centre, and `scan()` covers only +-90 deg;
- with a fresh scan the box range comes from `box_range(node.scan_points, bearing)`, not from `buf_lidar`. Put a
  wide enough cluster at the box's bearing and at the far range, as well as the target's own cluster beyond the edge;
- camera fixes fed through `try_sync_from_yolo` publish, so clear `published` before asserting;
- `lambda: t` in a loop captures the variable, so bind it.

Tests:
1. **One far box does not latch and the LiDAR follow goes on.** Track at +55 deg and 1.1 m, box at -21.7 deg and
   7.1 m: no latch, one `far-box waiting` line, gate unchanged by the box, and the next `track_with_lidar` publishes
   the left edge. It must fail on 4e17875 by an assertion.
2. **A second far box 0.1 s later at about the same bearing latches** with `reason=edge`, and `track_with_lidar`
   publishes nothing until an accepted camera fix.
3. **No confirmation** from a far box 0.6 s earlier, from one more than 20 deg away, or from one with the same `ty`.
4. **A near box still latches at once:** just inside `predicted range + 1.5 m`. Just outside waits.
5. **A box without a LiDAR return confirms a far box** (the rule `_rejected_box_conflicts` has now).
6. **Last camera fix older than `lidar_track_max_s`:** a far box latches at once.
7. **The waiting line is logged once per camera fix.**
Keep existing tests unchanged where possible. If one of them latched on a single far box, do not weaken it silently:
say which one, what it stood for, and why the new expectation is right.

Append an entry to `logs/codex.md`: what changed and why, and the known limits:
- a real person whose box has a far range now stops the robot one camera frame later than before;
- a false detection that repeats at the same place within 0.5 s, for example a post or a scarecrow, still latches.

Final message: what you changed; the test names; existing tests you touched; anything you could not do.

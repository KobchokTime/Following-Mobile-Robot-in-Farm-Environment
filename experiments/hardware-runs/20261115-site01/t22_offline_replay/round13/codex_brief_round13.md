IMPORTANT, tooling:
- Edit files ONLY with the apply_patch tool. Never write or rewrite a file through PowerShell.
- Do not run Python.
- Keep each file's existing line endings (`tests/test_walk_up.py` and `logs/codex.md` are CRLF).
- Re-read the changed regions after editing.
- Leave changes uncommitted.
- No push, no PR edits, no integration files, no robot.
- In tests, never pass floats to `range()`: build bearings as `base + k for k in range(...)`.
- Keep existing positional call sites valid, and pass new fields by keyword.

Codex, this is round 13 on T22. The branch is `codex/robot/t22-edge-track`, clean at db0cc7b (round 12).
`scripts/check.py` passes 307/307.

## Why
Round 12 stops LiDAR-only following outside the image 2.0 s after the last camera fix. That limit closed a
High audit finding (unbounded blind following), and it must stay bounded. It has one repeatable cost in the
digital twin, `blind_corner` seed 1, in both attempts:
- The LiDAR was following the real target. Its bearing peaked at about 71 deg and was closing on the image at
  15-21 deg/s, because the robot was turning towards it.
- The stop came at 59.0 and 60.5 deg, age 2.08 and 2.07 s. The target needed about 1 s more to re-enter the
  image. The robot stood still for 2.1 s instead, and the run failed on view share (0.841, 0.834).

So: after 2.0 s, keep following only while the LiDAR track is continuous AND the target is closing on the
image, with a hard cap at 3.5 s. Everything else stops at 2.0 s as now. When in doubt, stop.

## Changes (`ros2_yolo_ws/scripts/Image/sync_fusion_node.py`)

### 1. Parameters
- `lidar_out_of_view_hard_max_s`, default 3.5. Finite and >= `lidar_out_of_view_max_s`, else `ValueError`
  naming it. Equal to `lidar_out_of_view_max_s` turns the extension off.
- `lidar_out_of_view_closing_deg`, default 3.0. Finite and > 0, else `ValueError` naming it.
- Two named constants beside the other module or class constants: the largest gap between scans in a
  continuous chain, 0.3 s, and the closing window, 0.5 s.

### 2. The chain of published LiDAR-only fixes
- `self.lidar_chain`: a list of `(scan_time, bearing, range)`.
- Append in `track_with_lidar` immediately before its `publish_synced`, for assisted and non-assisted fixes.
  Append only when `self.scan_time` is newer than the last entry's: a reused scan is not new evidence.
- Clear it where an accepted camera fix sets `last_camera_fix`.
- When the gap from the last entry to the new scan is more than 0.3 s, start the chain again from the new
  entry. A chain is therefore always continuous.
- Drop entries older than needed (keep about 1.0 s).

### 3. `_out_of_view_stop(bearing, now, rng)`
Keep the early return for a bearing inside the image, and keep the `lidar_max_bearing` check first. Then:
- age <= `lidar_out_of_view_max_s`: allowed, as now.
- age > `lidar_out_of_view_hard_max_s`: stop, `detail=cap`.
- Between the two, allow only when all of these hold. Otherwise stop with the first detail that fails:
  1. `detail=gap`: the chain is not empty and `self.scan_time - chain[-1].scan_time <= 0.3`.
  2. `detail=side`: the bearing is on the same side as the last entry.
  3. `detail=jump`: the distance between the cluster and the last entry is at most
     `lidar_assist_speed_mps * max(0, self.scan_time - chain[-1].scan_time) + 0.08`.
  4. `detail=not-closing`: take the newest entry at least 0.5 s older than `self.scan_time`. It must exist,
     and `abs(bearing)` must be at least `lidar_out_of_view_closing_deg` smaller than its `abs(bearing)`.
- A refused tick publishes nothing, so it adds no entry, and the chain breaks after 0.3 s. Once broken it
  cannot build 0.5 s of history again without publishing, so the stop holds until the next camera fix. Check
  that this is true, and say so in a comment.
- Stop log: keep `[LIDAR] out-of-view stop bearing=.. age=.. reason=age|bearing` and append ` detail=..` when
  the reason is age. Still once per (fix, reason).
- Extension log, once per fix: `[LIDAR] extended follow bearing=..deg age=..s`. It must NOT start with
  `[LIDAR] out-of-view`, because the replay harness counts stops by that prefix.
- The function must not change the chain. `assist_with_lidar` and `track_with_lidar` both call it in the same
  tick and must get the same answer.
- No latch. A refused tick never moves the gate.

### 4. Keep everything else
All other rounds 3-12 behaviour stays unchanged: the 90 deg limit, the assist reference-age cap, covered mode,
the last-fix guard, edge exit, the memory-track latch, `lidar_track_max_s`.

## Tests (`tests/test_walk_up.py`)
Drive these tick by tick through `on_track_timer()` or `track_with_lidar()`, so the chain is built by the node
and never set by hand. Write one helper that steps scans every 0.1 s from a camera fix, with a given
bearing per tick. Fixture facts that broke earlier rounds:
- the gate only locks at a range of 0.5-1.0 m and a bearing within 15 deg, so lock it there first, then move
  its prediction;
- a cluster must be at least 0.15 m wide for `track_with_lidar`;
- `person()` returns its front 0.2 m nearer than its centre, and `scan()` covers only +-90 deg;
- camera fixes fed through `try_sync_from_yolo` publish, so clear `published` before asserting;
- `lambda: t` in a loop captures the variable, so bind it.

Tests:
1. **Closing target is followed past 2.0 s.** Bearing closes from 70 deg at 15 deg/s. It publishes at age 2.5
   and 3.0 s, with one `extended follow` line. This must fail on db0cc7b by an assertion.
2. **Hard cap.** The target closes slowly enough to stay out of view, but still at more than 3 deg per 0.5 s.
   Nothing is published out of view after 3.5 s, and the line says `detail=cap`.
3. **Constant bearing** (a bystander or a post beside the robot): stops at 2.0 s, `detail=not-closing`.
4. **Opening bearing** (the target walks away outwards): stops at 2.0 s, `detail=not-closing`.
5. **Gap:** scans missing for 0.4 s across age 2.0 s: stops, and does not start again afterwards even when the
   bearing closes again, until a camera fix.
6. **Jump:** a closing chain, then past 2.0 s the cluster is replaced by one farther away than the walking
   bound: not published, gate unchanged.
7. **A reused scan** (same `scan_time`) does not add an entry.
8. **A camera fix clears the chain**, through `try_sync_from_yolo`.
9. **Equal limits** (`lidar_out_of_view_hard_max_s` = 2.0) give the round-12 behaviour for test 1's target.
10. **Validation** of both new parameters.
Existing tests stay unchanged where possible. Say which ones you changed and why.

Append an entry to `logs/codex.md`: what changed and why, the new parameters, and the known limits:
- between 2.0 and 3.5 s identity still rests on the LiDAR only: a bystander walking towards the image on the
  same side, continuous with the target's cluster, is followed for up to 1.5 s more;
- inside the image the older `lidar_track_max_s` limit still applies.

Final message: per change, what you changed; the test names; anything you could not do.

IMPORTANT, tooling:
- Edit files ONLY with the apply_patch tool. Never write or rewrite a file through PowerShell.
- Do not run Python.
- Keep each file's existing line endings (`tests/test_walk_up.py` is CRLF).
- Re-read the changed regions after editing.
- Leave changes uncommitted.
- No push, no PR edits, no integration files, no robot.
- In tests, never pass floats to `range()`: build bearings as `base + k for k in range(...)`.
- Keep existing positional call sites valid, and pass new fields by keyword.

Codex, this is round 12 on T22. The branch is `codex/robot/t22-edge-track`, clean at 1cf69aa (round 11b).
`scripts/check.py` passes 299/299.

## Why: the independent audit of rounds 11/11b
The verdict: a read-only run is approved with changes, and motion is BLOCKED. The user approved this round
for findings 1-4. Line numbers below are at 1cf69aa, in `ros2_yolo_ws/scripts/Image/sync_fusion_node.py`.

1. **High. The covered-motion guard (`track_with_lidar`, lines 776-789) fixes one timing, not the hole.**
   - Its side choice comes from the sign of `last_camera_bearing - prev_camera_bearing`. On E6, 3987 of 7231
     consecutive camera-fix pairs differ by less than 1 deg, so that sign is mostly pixel noise.
   - With `prev_camera_bearing` None, which happens in 27 of 34 covered entries in the E6 inject sweep, the
     guard does nothing.
   - The with-motion side is not bounded at all: clusters at +30, +45 and +60 deg publish with no log line.
2. **High. A LiDAR-only follow outside the camera view is effectively unbounded.**
   - The walking-speed check in `assist_with_lidar` (lines 696-704) grows with `now - last[0]`. After about
     1 s it bounds nothing: about 49 deg per step at 1 m after 0.5 s.
   - On E6 nodrop there are 839 assisted publishes, 693 of them more than 90 deg off centre (behind the
     robot), up to 4.98 s after the last camera fix.
   - Probe U2: the assist publishes +28.5 deg while the target is at -22 deg, then 39 more times over 3.9 s.
3. **Medium. No test drives the `prev_camera_bearing` bookkeeping (line 987).**
   - Every covered test sets the attribute directly.
   - These mutations each pass 299/299:
     - M1: always None;
     - M2: the 1.0 s window dropped;
     - M4: `<= 0` becomes `< 0`.
   - M1 makes E6 drop4 d5 p30 turn wrong again.
4. **Medium. A stationary camera refuses a legitimate covered exit, and a refused cluster hides a valid
   one.**
   - With last equal to prev, everything more than `lidar_conflict_sep` away is refused on both sides.
   - `lidar_track` returns only the best cluster. A refused cluster nearer the prediction therefore hides a
     valid with-motion cluster: 0 publishes over 4.7 s.

The auditor also tested a cover-range rule (`cover < seen - 0.2`) as a mutation in round 10. It made E6
drop4 worse (6/420), because the edge path takes over as the prediction drifts. Do not change the cover test
in this round.

## Changes (`sync_fusion_node.py`)

### 1. Covered mode: filter by known camera motion before choosing a cluster (findings 1 and 4)
- **New parameter** `lidar_covered_motion_deadband_deg`, default 2.0. Validate it as finite, >= 0 and
  < `lidar_conflict_sep_deg`, else raise `ValueError` naming it.
- **Motion is known** only when `prev_camera_bearing` is not None and
  `abs(last_camera_bearing - prev_camera_bearing) >= deadband` (in radians). Its sign is
  `sign(last - prev)`. Otherwise motion is unknown.
- **Filter before choosing.** In the non-assisted branch of `track_with_lidar`, when
  `covered_fix == last_camera_fix`, filter the `far` points *before* calling `lidar_track`. Keep a point
  when:
  - its bearing is within `lidar_conflict_sep` of `last_camera_bearing` (either side), or
  - motion is known and `(bearing - last_camera_bearing) * motion_sign > 0`, which is the with-motion side.

  So with unknown motion, including a stationary camera or prev None, only points within the separation of
  the last camera bearing remain. With known motion, the against-motion side beyond the separation is
  removed, and a valid with-motion cluster is no longer hidden by a refused one (finding 4).
- **Log the filter.** If the filtered `lidar_track` finds nothing, or a different cluster, from the one the
  unfiltered `far` would give, log `[CONFLICT] covered-motion cluster=.. fix=.. prev=.. motion=known|unknown`
  once per (fix, side) for the cluster the unfiltered call found. Use the existing `covered_motion_logged`
  set. It is an info line, with no latch and no gate move.
- **Replace the old guard.** Remove the post-selection covered-motion block (lines 776-789). The filter
  replaces it. Keep the comment explaining the single-fix case, now saying that unknown motion keeps only
  clusters within the separation of the last camera bearing.
- **Covered speed bound.** After a cluster is chosen in covered mode (non-assisted), refuse it when its
  distance from the last camera position is more than `lidar_assist_speed_mps * (now - last_camera_fix) +
  0.15`.
  - The last camera position is (`last_camera_bearing`, `seen`), where `seen` is the same max-recent-range
    value already computed at line 750.
  - Log `[CONFLICT] covered-speed cluster=.. fix=.. moved=..m limit=..m` once per (fix, side), in a new
    set. No latch, no gate move.

### 2. Bound LiDAR-only following (finding 2)
- **Cap the speed check's reference age.** New parameter `lidar_assist_ref_max_s`, default 0.5, validated
  as > 0.
  - In `assist_with_lidar`'s walking-speed check, use `min(now - last[0], lidar_assist_ref_max_s)` in place
    of `now - last[0]`.
  - A chain of assists refreshes `assist_last` every scan, so a normal chain is unaffected. After a gap the
    reachable distance stays at about 0.83 m instead of growing.
- **Out-of-view limits.** New parameters `lidar_out_of_view_max_s` (default 2.0, > 0) and
  `lidar_max_bearing_deg` (default 90.0, > `camera_hfov_deg / 2`, at most 180). Validate them in the
  constructor.
  - Out of view means `abs(bearing) > radians(camera_hfov_deg / 2)`.
  - **In `assist_with_lidar`,** before `accept_lidar`, refuse (return None, gate unchanged) a cluster that is
    out of view and either:
    - more than `lidar_max_bearing_deg` from centre, or
    - with `now - last_camera_fix > lidar_out_of_view_max_s`.
  - **In `track_with_lidar`,** apply the same rule to the chosen bearing, assisted or not, before
    publishing. Do not publish, and do not move the gate.
  - Log `[LIDAR] out-of-view stop bearing=..deg age=..s reason=bearing|age` once per (fix, reason).
  - No latch. The controller's normal stop applies. A later camera fix resumes as usual.
- **Assist re-anchoring.** No code change. Note in a comment that the assist is now bounded by the
  reference age, the out-of-view limits and `lidar_track_max_s`.

### 3. Keep everything else
Keep the rest of rounds 3-11b unchanged:
- `edge_exit` for camera fixes only;
- the `last-fix` guard;
- the memory-track latch;
- `edge_rad` validation;
- the existing logs.

## Tests (`tests/test_walk_up.py`)
Each test asserts its preconditions. Each new behavioural test must fail on 1cf69aa by an assertion.

**Drive `prev_camera_bearing` through the real path (finding 3).** These tests accept camera fixes through
`try_sync_from_yolo` (or the same helper the existing tests use to feed boxes), never by setting the
attribute. They must kill these mutations, which you should describe in the log even though you cannot run
them:
- **M1** (`prev_camera_bearing` always None): two accepted fixes 0.14 s apart, with motion of -6.3 deg
  (+9.3 then +3.0). Then covered mode, and a cluster at -25 deg with the motion. Assert that it publishes:
  with M1 the motion is unknown and -25 is filtered out. Also assert that a cluster at +36.7 deg against
  the motion is not published, and that one `covered-motion` line names `motion=known`.
- **M2** (the 1.0 s window dropped): the same two fixes 1.2 s apart. Assert that `prev_camera_bearing` is
  None after the second fix, and that the -25 deg cluster is not published (`motion=unknown`).
- **Deadband boundary:** fixes 0.14 s apart with motion of 1.9 deg give unknown motion: a with-motion
  cluster 25 deg away is not published. Motion of 2.1 deg gives known motion: it is published.

**Finding 4.**
- Stationary camera (two fixes at the same bearing): a cluster within 20 deg of the last bearing still
  publishes, and one beyond it does not.
- A refused against-motion cluster nearer the prediction no longer hides a valid with-motion cluster: the
  valid one publishes on the first tick.

**Covered speed bound.**
- A with-motion cluster farther from the last camera position than the bound is refused, with one
  `covered-speed` line.
- One inside the bound publishes.

**Finding 2.**
- **Reference age:** an assist candidate after a 1.0 s gap since the last fix, 1.0 m away from it, is
  refused under the cap (`1.5 * 0.5 + 0.08 = 0.83 m`) and would have been accepted on 1cf69aa.
- **Out of view by age:** a cluster at -50 deg, `now - last_camera_fix` = 2.5 s, is not published and the
  gate is unchanged, with one `out-of-view stop ... reason=age` line. The same at 1.5 s publishes.
- **Out of view by bearing:** a cluster at -100 deg is refused with `reason=bearing`, both in
  `assist_with_lidar` (returns None) and in `track_with_lidar`.
- **The U2 probe geometry** (camera fix +3 deg, prediction +26 deg, isolated cluster +28.5 deg): the first
  assist is still accepted (in view and fresh). Then show that by 2.0 s after the camera fix nothing more
  is published out of view.
- **Validation:** each new parameter raises `ValueError` at construction for an out-of-range value.

**Existing tests.**
- Update the existing covered-motion tests (`test_covered_motion_guard_*`), which set the attribute
  directly, to the new semantics, or replace them with the tests above. Say which ones you changed and why.
- Keep the blind_corner covered-exit tests and every other test passing. If one must change, say which one
  and why.

Append to your `logs/codex.md` entry:
- what changed and why, per finding;
- the new parameters and their defaults;
- the mutations the new tests are meant to kill;
- known limits:
  - the cover test still counts the person's own return;
  - a with-motion cluster within the speed bound is still taken;
  - out-of-view following now stops at 2.0 s, which may cost twin scenarios; Claude measures that.

Final message: per change, what you changed; the test names; anything you could not do.

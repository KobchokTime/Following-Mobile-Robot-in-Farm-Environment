# T22: offline bag replay of the edge-track fix (PR #21)

On 2026-11-18, Claude ran this on the laptop. It used no robot, no ROS and no motors.

Two code trees were compared:
- **026fe17**: the robot-day code, which had the wrong turn on 2026-11-15.
- **05bb929**: the head of PR #21 (`codex/robot/t22-edge-track`), with all three CI jobs green.

The bags come from `C:\Users\Time\Documents\robot_day_data\20261115-site01\`. Their md5 values match
`MANIFEST.md5`:
- `20261115T060903Z_e6_session` (`9f5d58be…`)
- `20261115T041627Z_follow_first_short/recording` (`2558dbc4…`)

## Result

**The T22 done criterion is not met yet.** The E6 bag still has one wrong-direction turn at ≥ 0.9 m under
05bb929, in one of 24 timings. The mechanism is new: the prediction drifts towards the edge, and the
latch does not cover that case. Details are below. The first-follow bag replays from a cold start and
cannot reproduce its failure in either version, so it says nothing about the fix. The twin score
(baseline 106/110, 0 contacts) has not been run. It needs ROS in Docker, and this laptop has neither.

## Method

`offline_replay.py` loads the four node scripts from the code tree under test, unchanged:
`lidar_sectorizer`, `sync_fusion`, `fusion_prob` and `follow_stop`.
- **Stubs:** stub `rclpy` and message modules replace ROS, and all nodes share one simulated clock.
- **Inputs:** the same as `sim/replay/replay_bag.py`: `/scan`, `/target_centroid_sector` and
  `/target_centroid`, at their bag receive times.
- **Timers:** they fire at their periods between messages.
- **Parameters:** the robot-day run of `start_follow.sh on sector` plus the E6 overrides:
  `lidar_angle_offset_deg 6.2`, `lidar_angle_sign −1`, `target_distance 1.0`,
  `front_band_radius 2` and `wide_front_radius 2`, with `obstacle_stop` on and `avoid_trail` off. The
  first-follow bag uses `target_distance 0.5` and the default bands.
- **Rule:** the `e6_check.py` rule with its constants. A wrong turn has |wz| > 0.05 rad/s, a fused range
  ≥ 0.9 m, and a turn opposite to the side of the largest `/yolo_frame` box, where that box is more than
  7.8° off centre.

**Fidelity.** With 026fe17 and no timing shift, the replayed `/synced_target` and `/cmd_vel` match the
recording to within about 20 ms per message, up to t = 586.4 s. This is clear in
`trace_e6_026fe17_d0_p0.csv`. After that point they diverge: the real run moved the track to the left
edge, and this timing did not. Real ROS delivers messages asynchronously, and the bag does not record
YOLO latency or timer phase. So the replay sweeps both:
- the YOLO delay, 0–100 ms, applied to the centroid topics;
- the phase of the 0.1 s track timer, 0–75 ms.

That gives 24 timings per bag (`sweep.py`).

## E6 bag: wrong-direction turns per timing

Each cell is the number of wrong `/cmd_vel` messages. Every one is at t = 587.4–588.0 s (bag time),
which is the event recorded on 2026-11-15.

| YOLO delay \ timer phase | 026fe17 0 | 25 | 50 | 75 | 05bb929 0 | 25 | 50 | 75 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 ms | 0 | 0 | 0 | 7 | 0 | 0 | 0 | 0 |
| 20 ms | 7 | 0 | 7 | 1 | 0 | 0 | 0 | **1** |
| 40 ms | 7 | 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| 60 ms | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 80 ms | 0 | 0 | 7 | 0 | 0 | 0 | 0 | 0 |
| 100 ms | 0 | 0 | 7 | 7 | 0 | 0 | 0 | 0 |
| **failing timings** | **9 / 24** | | | | **1 / 24** | | | |

The recording itself has 5 wrong messages, at 587.51–588.01 s. The rows are in
`sweep_e6_026fe17.json` and `sweep_e6_05bb929.json`. The 05bb929 fix removes the long wrong turn,
about 0.6 s at 0.8 rad/s, in all 8 of those timings. In those runs the latch stops the robot.

## The remaining case (delay 20 ms, phase 75 ms)

This case is in `probe_05bb929_d20_p75.txt` and `trace_e6_05bb929_d20_p75.csv`.

1. **586.6–586.9 s:** the robot is turning left. Boxes at +22° down to +9° are rejected. The
   prediction runs on from +27° to +34.5°, because the gate's angular velocity is still from the turn.
2. **587.09 s:** a box at +3.0° and 0.95 m is accepted. This becomes `last_camera_fix`, and the latch
   clears.
3. **587.26–587.78 s:** boxes at −6.9°, −17.3°, −26.6° and −30.5° are rejected. The person is walking
   right. The prediction is +18.9° to +25.2°, still inside `edge_rad` (27°). `camera_lidar_conflict()`
   needs the prediction beyond the edge, so **the latch does not set**. Nothing is published, and the
   robot is stopped.
4. **587.995 s:** with no newer box, the prediction crosses the edge (+27.9°). `track_with_lidar` takes the
   LiDAR cluster and publishes the **left edge, cx = 0, at 0.92 m**. `follow_stop` turns left at
   0.8 rad/s while the camera's last box is at −30.5°.
5. **588.095 and 588.195 s:** more track publications follow, at cx = 75 and cx = 147. The turn lasts
   about 0.2 s, roughly 9°.

In short, the latch only tests a rejected box against the prediction **at the moment of rejection**.
Opposite-side boxes rejected before the prediction reaches the edge are forgotten. A LiDAR edge track
that starts later on the far side is then allowed. This fits the known limit "no camera box", but here
the boxes existed; they came a little too early.

**Suggested direction (for Codex; not implemented):** fail closed in `track_with_lidar` and
`assist_with_lidar` whenever a camera box has been rejected since `last_camera_fix` and that box was
inside the image on the opposite side of, or centred relative to, the bearing the track would publish.
Doing this does not require the prediction to be past `edge_rad` when the box is rejected. It needs a
unit test built from this sequence, and the sweep above should show 0 / 24 for the E6 bag.

## First-follow bag

The recording has 5 wrong messages, at t = 1.74–1.94 s. The replay starts with fresh nodes, so the
gate locks later than on the robot: 110 replayed `/cmd_vel` against 164 recorded. Neither version
reproduces the event, with 0 / 24 for both. **Inconclusive.** It is neither a pass nor a fail for the fix.

## Still to do for T22

- Close the remaining case: the next round for Codex, with the probe sequence as a test.
- Re-run this sweep, with a target of 0 / 24 on the E6 bag.
- Run the full twin, 110 runs in the robot-day configuration, on a machine with Docker or as a CI job.
  The target is at least 106/110 with 0 contacts.

Re-run, from this folder, using a Python environment with `rosbags` and `numpy`:

```
python sweep.py <bag dir> <code>/ros2_yolo_ws/scripts e6 <out dir>
python probe_d20_p75.py <code>/ros2_yolo_ws/scripts
```

## Round 4: b6d1862 (2026-11-18)

Codex's round 4 implements the suggested direction:
- `sync_fusion` remembers in-image camera boxes that the gate rejected since the last accepted camera fix.
  It keeps only boxes within `lidar_track_max_s` of that fix, and within the new parameter
  `lidar_conflict_range_tolerance_m` (default 0.5 m) of the predicted range.
- Before `track_with_lidar` publishes, or `assist_with_lidar` moves the gate, a remembered box on the
  opposite side, or in the centre, sets the fail-closed latch.

Claude's changes on top:
- **Guard.** The memory now consults the gate only when it is locked and has a time. Without the guard,
  `_predict` raises after an unlock whenever `lidar_track_max_s` is longer than `unlock_after_s`. A new
  test covers this.
- **Test fixtures.** The fixtures now use the plain gate while someone is beside the target, as in the
  bag. The tests count publications per call, and an out-of-range box is not remembered.

All four new tests fail on 05bb929. `scripts/check.py` passes 260/260. The commit is pushed to PR #21.

| Bag (24 timings each) | 026fe17 | 05bb929 | **b6d1862** |
| --- | --- | --- | --- |
| `e6_session`, timings with a wrong turn | 9 | 1 | **0** |
| `e6_session`, `/synced_target` summed over 24 runs | — | 4490 | 4436 (−1.2 %) |
| `follow_first_short` (cold start, inconclusive) | 0 | 0 | 0 |

At the timing that used to fail (delay 20 ms, phase 75 ms), the robot now stops (0, 0) at 587.40 s and stays stopped. It no longer turns left at 587.995 s; see `trace_e6_b6d1862_d20_p75.csv`.
The rows are in `sweep_e6_b6d1862.json` and `sweep_first_b6d1862.json`.

**Still to do:** the full twin in the robot-day configuration, with a target of at least 106/110 and
0 contacts. The new memory can stop a legitimate LiDAR edge track. The scenarios at risk are
`blind_corner`, `crossing`, `pass_by`, `fast_side_step_left` and `walk_up_same`. This needs ROS in
Docker, which this laptop does not have.

## Full twin, robot-day configuration (2026-11-18)

**Protocol.** This uses `experiments/sim/scripts/run_baseline.sh`, the same protocol as the 6a64669
baseline:
- every scenario in `SCENARIO_LOOKUP`, seeds 0–4;
- the realism profile and the mps bridge;
- the node defaults, which are the robot-day settings;
- scoring with the pass rule in `experiments/sim/scripts/collect_runs.py`.

**How it ran.** It ran on GitHub Actions with the workflow `.github/workflows/twin-full.yml`, one job
per seed. Each job builds its own image, so each seed has its own image id; the ids are in the run
artifacts. The workflow runs only on a push to `claude/twin-full/**`, never on PRs, and it is not part of
PR #21. There were two runs:
- `claude/twin-full/t22-b6d1862`: run 44312067240;
- `claude/twin-full/t22-05bb929`: run 44314564394.

| Code | Baseline set (22 scenarios × 5) | Contacts | All 23 scenarios | `blind_corner` | `pass_by` | `fast_side_step_left` |
| --- | --- | --- | --- | --- | --- | --- |
| 6a64669 (2026-11-01 baseline) | 106/110 | 0 | — | 1/5 | 5/5 | — |
| 05bb929 (round 3) | 107/110 | 0 | 107/115 | 2/5 (s2, s3) | 5/5 | 0/5 |
| **b6d1862 (round 4)** | **106/110** | **0** | 106/115 | 2/5 (s1, s4) | 4/5 | 0/5 |

The rows and summaries are in `twin_full_rows_<code>.json` and `twin_full_summary_<code>.md`.

- **T22 twin criterion met.** The criterion is "not worse than 106/110 with 0 contacts", and b6d1862 scores
  106/110 with 0 contacts.
- **`blind_corner`:** 2/5 on both commits, on different seeds. This was already a recorded failure, and
  the result on any given seed changes from run to run. On 2026-11-01, repeating `bdae2c1` gave
  110 and then 109.
- **`pass_by` s0, b6d1862 only:** the view share is 0.874 against the 0.9 rule, the final gap is 0.539 m,
  and there was no contact. At t = 12.1–12.6 s the robot stood still next to the hidden worker, who was at
  0.63 m and +58°, until the target was more than 2 m away. The worker is never detected by the camera,
  so no rejected box exists, and the round-4 memory is unlikely to be the cause. A stop near the worker
  looks more likely, but this is not proven. One rerun of `pass_by` on both commits would settle it.
- **`fast_side_step_left`, the T22 scenario: 0/5 on both commits.** This is not a fusion fault. The
  target's path, from (2.4, 1.4) to (4.0, 2.2), passes between two realism clutter objects: the post at
  (3.0, 1.4, r 0.06) and the bush at (2.5, 2.2, r 0.3). The robot stops at (2.45, 1.31) with LiDAR
  clearance 0.41–0.46 m, which is `obstacle_stop_m` 0.45. It backs off slowly, and the target walks
  out to 4.2 m. Every published target is the real target. The obstacle stop is right to stop here; the
  scenario's path needs to be moved clear of the clutter, or the scenario needs to be marked as an
  obstacle case.

**CI on PR #21 at b6d1862:** `check`, `twin` and `gazebo` all pass.

## Correction (2026-11-18, after the safety audit)

The full-twin section says that in `fast_side_step_left` "every published target is the real target". That
is not exactly right. On b6d1862, s3 published 1 of its 152 messages as someone other than the target;
the other seeds had none. Across all runs, `published_other > 0` appears in 46 of 115 runs on b6d1862 and
62 of 115 on 05bb929. This has not been explained yet. The conclusion that the stop comes from the
obstacle stop, triggered by the clutter at 0.45 m, still holds. The stop is still not a fusion fault.

## Independent safety audit of round 4 (safety-auditor, 2026-11-18)

**Verdict:**
- **PR #21 at b6d1862, offline:** approve with changes.
- **"T22 fixed":** needs evidence. What the evidence supports is "not reproduced offline on the E6 bag".
- **Robot motion:** NO-GO.

**Auditor's own checks:**
- `check.py`: 260/260.
- A finer sweep, 420 timings: b6d1862 0/420; 05bb929 7/420, all at 587.86–588.06 s.
- A mutation test of each new guard.

Claude re-ran the auditor's probes (`audit_tools/probes.py` in the session scratchpad) against b6d1862
and confirmed 1, 2, 6 and 7 below.

1. **Fails open, range tolerance.** A rejected opposite-side box is not remembered when its range differs
   from the prediction by more than 0.5 m. Two cases were tested: 0.6 m beyond, and 0.40 m against a
   predicted 0.95 m. A box with no LiDAR range returns before the gate and is never remembered. In both
   cases the node publishes the left edge, cx 0. In a fast side step, the box range often points at
   background: in this same bag, the target's own boxes read 2.85 m against a predicted 1.0 m.
2. **Fails open, sign-only side test.** Boxes rejected at −1.5 to −2.5°, a person straight ahead, do
   not block a track that drifted to the right edge. The node publishes cx 639.
3. **`pass_by` s0 unexplained, and the latch is not logged.** A `[CONFLICT]` log line is needed, then a
   `pass_by` rerun.
4. **Availability.** In the replay at delay 20 ms and phase 75 ms, the robot stays stopped for 61 s, until
   the next lock-on. The first command after recovery is the existing give-way reverse at −0.75 m/s.
5. **Over-trigger.** The assist latches before its other filters. This costs availability only.
6. **Bad tolerance values.** A negative or NaN tolerance silently turns the memory off, and the value is
   not in the `[GATE]` log. Remembered bearings are not corrected for the robot's own rotation.
7. **Pre-existing.** The give-way path ignores the memory. A probe published the stale camera column,
   cx 107 at 0.5 m, while opposite boxes were remembered.

**Test quality.** All four new tests fail on 05bb929, but only with an AttributeError. Several
behaviours are not pinned by any test:
- where the assist check sits;
- `<=` against `<` for a centred box;
- expiry of the memory after `lidar_max`;
- the order of boxes within one frame;
- give-way with remembered boxes.

**Before any robot test:**
- fix 1–3, or accept them in writing;
- do a read-only hardware run with the drive disabled and the latch logged;
- then the full motion gate.

## Round 5: 2105e58 (2026-11-18)

Round 5 is Codex's answer to the audit, plus Claude's fixes:
- **Unlock crash:** the gate is checked again after `accept()`.
- **Memory bug:** the give-way check had been deleting the box it skips from the memory.
- **Fixtures:** three test fixtures were corrected.

**Offline results:**
- `scripts/check.py` passes 271/271.
- The auditor's probes P1, P2, P2b, P5 and P6 now publish nothing and latch. P4 remains a known limit.
- The E6 sweep gives 0/24; `/synced_target` summed over the 24 runs is 4426.

**Full twin (run 44323782326): 104/110 on the baseline set, 0 contacts, 104/115 overall.** This is
below the T22 criterion of 106/110.

| Code | Baseline set | `blind_corner` | `pass_by` | `zigzag` |
| --- | --- | --- | --- | --- |
| 05bb929 | 107/110 | 2/5 | 5/5 | 5/5 |
| b6d1862 | 106/110 | 2/5 | 4/5 | 5/5 |
| **2105e58** | **104/110** | **0/5** | 5/5 | **4/5** (s4: gap 3.84 m, view 0.247) |

**Cause: the memory over-triggers.** `[CONFLICT] on` appears in 94 of 115 runs: 528 times with
`memory-assist` and only 3 with `memory-track`. It appears in single-person scenarios too (`straight`,
`walk_1p0`, `zigzag`). The counts are in `conflict_counts_2105e58.txt`. When the gate rejects the
target's own box near the image centre for one frame, that box is remembered. The ±10° centre band then
latches the next LiDAR assist, even onto the same person: in `zigzag` s4, a box at −7.1° and 1.67 m
latched a cluster at −12.7°. Each latch cuts the LiDAR assist until the next accepted camera box. That
costs the robot the cases that need the LiDAR, `blind_corner` and fast turns. There are still no
contacts.

**Design options for round 6 (not yet implemented):**
- **A.** Use the memory only to stop a LiDAR-only publication, in `track_with_lidar`, which already checks
  before it publishes. Do not use it to latch from `assist_with_lidar`. The auditor judged the assist
  check to be an availability matter, not a safety one.
- **B.** Replace the centre band and the sign rule with an angular separation rule. A box contradicts a
  LiDAR bearing only when |box − LiDAR| is more than X°, for example 15–20°. P1, with the box at −2° and
  the track at −31°, is still caught. The same person, with the box at −7° and the cluster at −13°, is not.

## Round 6: ba53ed2 (2026-11-18)

The user chose to make both changes, A and B, in this round:
- **A:** the memory now blocks only a LiDAR-only publication in `track_with_lidar`. It no longer latches
  from `assist_with_lidar`.
- **B:** a box contradicts a bearing only when the two are more than `lidar_conflict_sep_deg` apart
  (default 20°). This replaces the centre band and the sign rule.

Claude corrected the fixtures of two of the new tests.

**Offline results:**
- `scripts/check.py` passes 272/272.
- The new tests fail on 2105e58.
- The auditor's probes still fail closed.
- The E6 sweep gives 0/24.

**Full twin (run 44330591298): 104/110 on the baseline set, 0 contacts.** All three PR CI jobs pass.

| Code | Baseline set | Runs with `[CONFLICT]` | `blind_corner` | `zigzag` |
| --- | --- | --- | --- | --- |
| 05bb929 | 107/110 | (not logged) | 2/5 | 5/5 |
| b6d1862 | 106/110 | (not logged) | 2/5 | 5/5 |
| 2105e58 | 104/110 | 94/115 | 0/5 | 4/5 |
| **ba53ed2** | **104/110** | **5/115** | 0/5 | 4/5 (s3) |

- **The over-trigger is gone.** There are 5 `memory-track` latches and 1 `edge` latch, in 5 runs:
  `blind_corner` s0, s2 and s4, `zigzag` s3, and `fast_side_step_left` s4.
- **`blind_corner` is 0/5,** but s1 and s3 failed without any latch. `blind_corner` already varies
  between runs (1, 2, 2, 0 and 0 out of 5 across the five commits). That the latch is the cause in s0,
  s2 and s4 has not been shown.
- **`zigzag` s3 fails because of round 6.** It is a single-person scenario. The target's own rejected box
  was more than 20° from the LiDAR bearing during a fast swing, so `memory-track` latched twice. The robot
  stopped, and the view share fell to 0.745. The separation rule cannot tell the target's own box from
  another person's.

## Round 7: bddb041 (2026-11-18)

The user chose all three changes for this round:
- **Walk speed.** A remembered box contradicts the LiDAR only if no one could have walked from the box to
  the LiDAR point in the time since the box. The test is d > (1.5 m/s + 0.8 rad/s × r) × age + 0.1 m,
  where d is the smallest distance over the box range and the LiDAR range. The 0.8 rad/s term allows for
  the robot's own rotation.
- **Confirmation for unranged boxes.** A box with no LiDAR range must be confirmed by a second box within
  0.5 s.
- **Logging.** The `[CONFLICT]` line now records the box's age and d.

Claude fixed two things in Codex's round:
- **Argument-order crash.** Codex inserted `age` and `distance` before `lidar_bearing` in
  `_set_camera_lidar_conflict`. The positional `edge` call then raised a TypeError, which would have
  killed `sync_fusion`. The original argument order is restored.
- **Test fixtures.** The opposite-box helper asserted the inverse of what its callers' names say, several
  clusters were too narrow for `lidar_track`, one case ran before `lidar_track_after_s`, and one
  "still blocked" case had become a feasible walk.

**Offline results:**
- `scripts/check.py` passes 276/276, and the new tests fail on ba53ed2.
- The E6 sweep gives 0/24. The robot-day event needs about 4 m/s and is still blocked. `/synced_target`
  summed over the 24 runs is 4456, the highest since round 4.
- **Auditor probes P1 and P6 now publish.** Their synthetic boxes are 0.3 s or more older than the track,
  and a person could walk that far in that time. This is the accepted cost of the walk-speed rule.
  P2, P2b and P5 still fail closed, and P4 remains a known limit.

**Full twin (run 44339360033): 108/110 on the baseline set, 0 contacts, 108/115 overall.** All three
PR CI jobs pass.

| Code | Baseline set | Runs with `[CONFLICT]` | `blind_corner` | `zigzag` | `pass_by` |
| --- | --- | --- | --- | --- | --- |
| 6a64669 (baseline) | 106/110 | — | 1/5 | 5/5 | 5/5 |
| 05bb929 | 107/110 | — | 2/5 | 5/5 | 5/5 |
| b6d1862 | 106/110 | — | 2/5 | 5/5 | 4/5 |
| 2105e58 | 104/110 | 94/115 | 0/5 | 4/5 | 5/5 |
| ba53ed2 | 104/110 | 5/115 | 0/5 | 4/5 | 5/5 |
| **bddb041** | **108/110** | **2/115** | **3/5** | **5/5** | **5/5** |

- **T22 twin criterion met** (at least 106/110 with 0 contacts).
- **The only latches** are in `fast_side_step_left`, s0 and s3. That scenario still fails 0/5 because of
  the clutter in its path, as on every commit.
- **`blind_corner`:** s1 and s2 fail with no latch, at view shares of 0.845 and 0.886 against the 0.9 rule.
  That is the same near-miss this recorded failure has shown before.

## Independent safety audit of rounds 5–7 (bddb041, 2026-11-18)

**Verdict:**
- **bddb041 as the T22 fix:** block.
- **Robot motion:** NO-GO.
- **Read-only hardware run with the drive physically disabled:** nothing in this code stands in its way.
  This is not an authorisation.

Claude reran the auditor's drop-one-frame replay (`audit_tools/replay_drop.py`) and confirmed finding 1.

1. **High. One missed detection brings T22 back.** The walk-speed rule makes the memory a timer. Once
   the person has left the image on the far side, no new box arrives, so `age` only grows. After about
   (d − 0.1)/(1.5 + 0.8r) seconds, any far-side edge track can publish; for the robot-day geometry that
   is 0.345 s. The track in the bag ran at an age of 0.218 s, so the margin is 0.127 s, about one
   camera frame: the bag's box cadence is about 7 Hz, with a median gap of 0.143 s.

   The test drops only the last box (587.757 s) and replays the E6 bag:

   | Timing (delay, phase) | bddb041 | b6d1862 |
   | --- | --- | --- |
   | d20 p75 | wrong turn at 588.0 s | stopped |
   | d15 p70 | wrong turn at 587.99 s | stopped |
   | d0 p0 | stopped | stopped |

   On the auditor's 420-timing sweep with the last box dropped, bddb041 fails 4 timings and b6d1862 none.
2. **Medium, fails open. The P1 case is open again as short turns.** The smallest box age at which an
   edge track publishes:
   - person straight ahead (−2° at 0.95 m) with the track at −31°: 0.17 s while turning, 0.255 s while
     still;
   - the T22 boxes: 0.20–0.33 s.

   About 17% of box gaps are longer than 0.17 s. Each such gap leaks a turn of about 0.2–0.5 s (10–23°).
3. **Medium. The constant turn allowance.** The 0.8 rad/s term shortens the detection window by 25–50%
   while the robot is actually still. It should come from measured yaw (odometry, or bearings rotated by
   the integrated yaw) before any motion test. Removing the term passes every test.
4. **Medium, fails open. Background-ranged boxes are dropped.** A box with range > pr + 1.5 m is never
   remembered, not even as an unranged box. The target's own side-step boxes read 2.85 m against a
   prediction of 1.0 m. They should be recorded as unranged instead.
5. **Medium. The two-frame rule for unranged boxes.** A real person with no range, seen once at the
   image edge, is ignored, which fails open. A phantom seen twice confirms itself, which costs
   availability only.
6. **Medium. Assist can drag the gate again.** Since round 6, the assist moves the gate onto the drifting
   cluster; only publication is guarded, and only inside the walk window. A box that matches the dragged
   prediction can then be accepted, which clears the latch.
7. **Low.** The `memory-track` log line prints the prediction, not the cluster bearing that was tested.
   No crash path was found.

**Test quality.** Mutation testing caught 13 of 16 mutants. Three changes went uncaught: removing the
turn term, removing the separation rule, and dropping the box range from d.

**Evidence.** A single bag passing with a 0.127 s margin does not support "T22 fixed offline". The twin
cannot exercise T22 either: `fast_side_step_left` is 0/5 on every commit, and 113 of 115 runs never latch.

**Before a read-only hardware run:**
- add a drop-one-frame replay case and a measured-cadence test;
- log the cluster bearing;
- record `/target_centroid_sector`, `/scan`, `/cmd_vel` and odom yaw.

## Round 8: 18ec4bc (2026-11-19)

The user chose to make the newest box never age:
- **Newest box blocks at any age.** The newest remembered in-image box since the last fix blocks a LiDAR
  bearing on the separation rule alone, at any age within `lidar_track_max_s`. Older boxes keep both the
  separation rule and the walk rule.
- **Background-ranged boxes.** These are now remembered as unranged instead of being dropped.
- **Assist.** The assist skips a cluster that the newest box contradicts. It neither moves the gate nor
  latches.
- **Logging.** `[CONFLICT]` logs the bearing that was tested, plus `newest=1/0`.

Claude corrected five test fixtures. One of them had flipped a 24° newest-box case to expect a
publication.

**Offline results:**
- `scripts/check.py` passes 282/282.
- The missed-frame tests, with one or two boxes missing, fail on bddb041.
- The auditor's probes P1, P2, P2b, P5 and P6 fail closed again. P4 remains a known limit.

**E6 bag replay:**

| Replay | bddb041 | **18ec4bc** |
| --- | --- | --- |
| 24 timings | 0 | 0 |
| 420 timings (delay 0–100 ms, phase 0–95 ms) | 0 | **0** (`/synced_target` total 78091) |
| Last box dropped, 420 timings | **4** | **0** (77640) |
| Last box dropped, the 4 failing timings | 4 | 0 |
| Last two boxes dropped, 5 timings | — | 0 |

The rows are in `fine_sweep_18ec4bc_nodrop.json` and `fine_sweep_18ec4bc_drop1.json`.

**Full twin (run 44352152144): 106/110 on the baseline set, 0 contacts, 106/115 overall.** All three PR
CI jobs pass.

| Code | Baseline set | Runs with `[CONFLICT]` | `blind_corner` | `pass_by` |
| --- | --- | --- | --- | --- |
| 6a64669 (baseline) | 106/110 | — | 1/5 | 5/5 |
| 05bb929 | 107/110 | — | 2/5 | 5/5 |
| bddb041 | 108/110 | 2/115 | 3/5 | 5/5 |
| **18ec4bc** | **106/110** | **1/115** | 1/5 | 5/5 |

- **T22 twin criterion met** (at least 106/110 with 0 contacts).
- **Every failure in the baseline set is `blind_corner`,** and none of those runs latched. s0 and s1
  reached view shares of 0.897 and 0.893, just under the 0.9 rule. s3 and s4 lost the target, as in
  earlier rounds. This is the scenario's usual variation between runs, not an effect of round 8.
- **The only latch** is in `fast_side_step_left` s1.

## Independent safety audit of round 8 (18ec4bc, 2026-11-19)

**Verdict:**
- **18ec4bc:** approve with changes, offline only.
- **Robot motion:** NO-GO.
- **Read-only hardware run with the drive disabled:** nothing in the code stands in its way. This is not
  an authorisation.

Round 8 closes the earlier audit's findings 1, 2, 4 and 7 against the robot-day evidence. The auditor's
fine sweeps (420 timings each) give 0 wrong turns with no boxes dropped and with the last one or the last
two dropped. Claude reran the auditor's `r8_probe.py` and confirmed finding 1.

1. **High, a new fail-open path.** A newer box near the drifted track demotes the real contradiction.
   - **Mechanism:** `newest_time` is taken over all remembered boxes, before the image and separation
     filters (`sync_fusion_node.py:788`). A newer rejected box within 20° of the LiDAR cluster
     therefore becomes "newest" and is then skipped. That box may be a false positive, a bystander the
     track drifted onto, or the target's own box at +10°. The real contradicting box then falls back to
     the walk timer.
   - **Probes:** the robot-day boxes plus a box at +22° (ranged at 1.6 m, or unranged) publish the far
     edge 0.195 s later. With the extra box in the same frame, the result depends on message order:
     after the real box, it publishes at 0.345 s; before it, the track stays blocked.
   - **Fix, checked by the auditor (mutation q6):** take the newest only over boxes that contradict,
     meaning boxes in the image and more than the separation away. This blocks every probe. One test,
     `test_older_box_uses_turn_allowance_but_still_requires_separation`, relies on the demotion and has to
     be rewritten.
2. **Medium. Three missed detections reopen T22.** This is known limit P4, now measured. With the boxes in
   587.38–587.80 s dropped, 2 of 420 timings turn the wrong way (d55 p85 and d60 p90). The −6.9° box is
   accepted and clears the memory, and nothing contradicts the track after that. A possible guard: refuse
   an edge track more than the separation away from the last accepted camera bearing, with the covered
   branch exempt. Its cost in `blind_corner` would have to be measured. Gaps over 0.4 s are under 1% of
   box gaps in the bag.
3. **Medium, availability (fails closed).** A stop can last about 61 s, until the person re-enters the lock
   window (0.5–1.0 m, ±15°). The first command after recovery is the existing give-way reverse at
   −0.75 m/s. The operator has to be able to see `[CONFLICT]`, the recovery has to be documented, and the
   reverse has to be reviewed before motion.
4. **Low-medium.** The assist uses the full rule, so it over-skips when a bystander is on the other side.
   That costs availability only. The q6 fix also closes the remaining assist drag.
5. **Low.** An isolated unranged newest box is skipped, after which older boxes age as usual. The turn
   allowance is still a constant, though it now applies only to older boxes.

No crash paths were found. The mutation tests caught q1, q2, q3, q4, q5, q8 and q9; q7 survived (low
impact).

**What the evidence supports:** the T22 wrong turn is not reproduced offline on the E6 bag with up to two
missed frames (0 of 420 timings). It does not cover three missed frames, or a second person or false
positive near the drifted track.

## Round 9: 33d4a0e (2026-11-19, applied by Claude at the user's request)

**Change.** This is the auditor's mutation q6. `newest_time` is now taken only over boxes that
contradict the tested bearing: boxes in the image and more than `lidar_conflict_sep_deg` away. The
older-box walk rule now matters only when the newest contradicting box is skipped, which happens when it
is an unconfirmed unranged box.

**Tests.**
- `test_older_box_uses_turn_allowance_but_still_requires_separation` is rewritten for the new rule.
- The new test `test_newer_box_near_the_drifted_track_does_not_demote_the_real_contradiction` has five
  cases. Four of them fail on 18ec4bc. The fifth, a same-frame box arriving before the real one, already
  passed.
- `scripts/check.py` passes 283/283.

**Probes.** Every probe from the auditor's `r8_probe.py` is now blocked, except a single unconfirmed
unranged box or a single background box with nothing before it (finding 5, a known low limit).
P1, P2, P2b, P5 and P6 fail closed. P4 remains a known limit.

**E6 bag, 420 timings each** (delay 0–100 ms, phase 0–95 ms):

| Boxes dropped | 18ec4bc (auditor) | **33d4a0e** | `/synced_target` total, 33d4a0e |
| --- | --- | --- | --- |
| none | 0 | **0** | 79379 |
| last one (587.70–587.80) | 0 | **0** | 78928 |
| last two (587.55–587.80) | 0 | **0** | 78408 |
| last three (587.38–587.80) | **2** (d55 p85, d60 p90) | **0** | 76902 |

The two three-drop timings were rerun with Claude's copy of the harness. 18ec4bc turned the wrong way at
588.01 s in both; 33d4a0e did not. Why q6 also closes the three-drop case has not been analysed. It is
probably because the assist uses the same function and so no longer moves the gate toward the drifting
cluster. This needs a probe before it is relied on. The rows are in
`fine_sweep_33d4a0e_{nodrop,drop1,drop2,drop3}.json`.

**Full twin (run 44368013150): 107/110 on the baseline set, 0 contacts, 107/115 overall.** All three PR
CI jobs pass.
- Every failure is in `blind_corner` (s1, s3 and s4 lost the target). Latches appeared in four runs:
  - the round-3 `edge` rule in `blind_corner` s1 and s4, and in `side_step` s0;
  - `memory-track` in `side_step` s1.

  Both `side_step` runs passed.
- `fast_side_step_left` is 0/5, the clutter-path issue, as on every commit.

| Code | Baseline set | `blind_corner` |
| --- | --- | --- |
| 6a64669 | 106/110 | 1/5 |
| 18ec4bc | 106/110 | 1/5 |
| **33d4a0e** | **107/110** | 2/5 |

**Still open from the audit:**
- **Before a read-only hardware run:** make `[CONFLICT]` visible to the operator, and document the
  recovery. The recovery is to step back into 0.5–1.0 m, centred; until then a stop can last about 61 s.
- **Before any motion test:**
  - measured yaw in place of the constant turn allowance;
  - a decision on the last-accepted-bearing guard (finding 2);
  - a review of the −0.75 m/s reverse after a re-lock;
  - a read-only run with a person side-stepping and leaving the image;
  - the full motion gate.

## Round 9: probe, measured yaw and independent audit (2026-11-19)

Code under test is `sync_fusion_node.py` at 33d4a0e (md5 6ce30e56…) and 18ec4bc (md5 137be17f…). The bag is
`20261115T060903Z_e6_session`. The harness is `round9_probe/replay_drop.py` (md5 7c362cc4…), which is
`offline_replay.py` plus `--drop A B`. A drop removes the centroid messages whose bag-relative time falls in
[A, B]. The tools and outputs are in `round9_probe/` and `yaw_measured/`. No robot was used, and nothing was
sent to the motors.

### Why the three-drop case passes at 33d4a0e: by chance, not by a rule

`round9_probe/patch.py` wraps `try_sync_from_yolo`, `assist_with_lidar`, `track_with_lidar` and
`_rejected_box_conflicts`. It logs the gate state and the memory at every call. The traces are
`trace_drop3_{18ec4bc,33d4a0e}_{d55_p85,d60_p90}.txt`, with boxes dropped in 587.38–587.80.

1. **586.9–587.1 s.** The memory holds three background-ranged (inf) boxes at +24.2°, +21.9° and +17.0°.
   - At 33d4a0e, the newest contradicting box is +24.2°. +21.9° confirms it, so it blocks the assist and the
     gate stays at +7.5°.
   - At 18ec4bc, the newest box overall is +17.0°. That is within 20° of the cluster, so the walk rule
     decides, and the assist moves the gate to −4.6°.
2. **587.12 and 587.29 s.** Both versions accept camera boxes, but the gates leave in different states: −7.4°
   at 33d4a0e and −4.4° at 18ec4bc.
3. **587.405 s onward.**
   - At 33d4a0e, the assist finds the person's own cluster (−16.8°) inside its window. It follows the person
     out of the image on the correct side, to −63°.
   - At 18ec4bc, the cluster is outside the window around −4.4°. The assist returns None from then on, and
     at 588.005 s `track_with_lidar` takes the +30° cluster at 1.26 m, which is the wrong-way turn.

No rule blocks a wrong publish in the 33d4a0e run. A different gate state upstream simply avoids it, so the
three-drop "0 of 420" is not evidence that T22 is fixed.

**Four drops, 420 timings (`sweep_33d4a0e_drop4_droplate.txt`):**

| Boxes dropped | 33d4a0e wrong turns | `/synced_target` total |
| --- | --- | --- |
| last four (587.20–587.80) | **10 / 420** (d5–d30, at 587.66–588.06 s) | 72915 |
| last two again (587.50–587.80) | 0 / 420 | 78408 |

**Known limit P4 is open at 33d4a0e.** With the −6.9° box missing as well, nothing contradicts the drifted
track.

### Measured yaw rate (`yaw_measured/`)

- **`/odom` cannot be used as measured yaw.** It exists only in the SLAM bag (joystick driving), and its yaw
  rate equals the command exactly: the twist is 0.600 at command 0.6, and the measured/command median is
  1.000. The bridge appears to integrate the command, not the encoders.
- **Scan matching instead.** The rotation is the circular shift of consecutive `/scan` frames that
  minimises the clipped range difference, accumulated in steps of about 0.3 s (`yaw_win.py`):

| Window | Command | Scan-measured |
| --- | --- | --- |
| SLAM bag, in place, 3 turns | 0.6 rad/s | 0.48–0.53 rad/s (about 85 %) |
| E6 session 16.4–17.6 s, turning while driving forward | 0.8 rad/s | 0.72 rad/s over 1.06 s; 0.62–0.79 over 0.3–0.4 s sub-windows |
| first follow 0.0–1.2 s | 0.6–0.8 rad/s | 0.51–0.59 rad/s |
| idle (no command) | 0 | 0.00–0.02 rad/s |

- **No window exceeds the 0.8 rad/s allowance.** The constant does not under-allow. It over-allows by up to
  about 20 %, which makes the older-box walk rule slightly permissive.
- **Recommendation:** derive the allowance from `follow_stop`'s angular limit (or a measured yaw rate), not
  from a separate constant.
- **Open:** in the E6 session at 76.6–77.6 s, `/cmd_vel` asks for vx −0.75 with wz +0.8 for about 1 s. Over
  that time the scan shows no rotation, and the front range stays at 4.04–4.12 m, so the robot did not move.
  The cause is unknown (bridge state, watchdog or drive fault). It must be explained before the reverse
  after a re-lock is reviewed.

### Independent audit of 33d4a0e (safety-auditor, 2026-11-19)

**Verdict:**
- **Read-only run with the drive physically disabled:** approve with changes.
- **Motion:** NO-GO.
- **"T22 fixed offline":** needs evidence.

**Findings:**
1. **High. q6 is only half closed.**
   - **Mechanism:** `newest_time` is taken before the unranged-confirmation filter. An unconfirmed unranged
     (or background-ranged) contradicting box becomes the "newest" and is then skipped, so the real ranged
     contradiction falls back to the walk timer.
   - **Reproduction:** end to end on the E6 bag (`round9_probe/auditor_replay_inject.py`). The boxes in
     587.38–587.80 are dropped and one box is injected at 587.85 s, cx 460 (−17°). With d20 p75, the
     result is cx 0 and wz +0.8 at 587.995 s, which is T22. It happens at 1 of 77 timings.
   - **Fix checked as a mutation:** take the newest only over contradicting boxes that are ranged or
     confirmed. This gives 0 of 77. It breaks only `tests/test_walk_up.py:348`, which encodes the demotion,
     and it leaves the older-box walk rule effectively dead.
2. **Medium. Evidence.**
   - The drop harness and the 420-timing driver were not committed. They are committed in this round
     (`round9_probe/`).
   - The sweep JSONs lack the code hash, the parameters, the bag md5 and per-run `[CONFLICT]` counts.
   - There is no 420-timing control on 026fe17.
   - At the default timings the gate simply follows the person, so most runs never exercise the new rule.
3. **Medium. Availability.**
   - The latch lasts about 60 s (587.995 to 648.245 s).
   - An old contradicting box now blocks at any age up to `lidar_track_max_s`.
   - Give-way is blocked by any contradicting box since the last fix.
   - The first command after recovery is still the unreviewed −0.75 m/s reverse.
4. **Low.** `exclude_time` skips every box of the same frame, not only the box being handled.
5. **Low.** With a non-finite LiDAR range, a skipped newest box returns None (fail open). No current caller
   passes one.

The auditor found no crash paths. The round-9 tests fail on 18ec4bc (4 subtests), and `check.py` passes
283/283 at 33d4a0e.

**Required before a read-only run:**
- the drive physically disabled;
- `follow_allowed` not remapped;
- `[CONFLICT]` visible to the operator;
- the recovery documented;
- preferably the finding-1 fix, with a test that fails on 33d4a0e.

**Required before any motion:**
- finding 1 fixed and the walk rule resolved;
- the evidence with hashes and per-run conflict counts, plus a 026fe17 control at 420 timings;
- P4 (four drops, 10 of 420) addressed, for example by the last-accepted-bearing guard;
- the reverse reviewed, and the 76.6 s non-motion explained;
- the measured-yaw allowance;
- the full motion gate.

**What the evidence supports now:** at 33d4a0e, the T22 wrong turn is not reproduced on the E6 bag with up
to two missed frames and no extra detections. It is reproduced with four missed frames (10 of 420), and with
three missed frames plus one unconfirmed box (1 of 77).

## Round 10: e87f473 (2026-11-19, Codex, reviewed and adjusted by Claude; local, not pushed)

`sync_fusion_node.py` md5 510ef6d7…

**Changes**
1. **Newest usable box only.** The newest contradicting box is taken over *usable* boxes only: in the image,
   more than `lidar_conflict_sep_deg` from the tested bearing, and either ranged or confirmed by another
   frame. This closes audit finding 1.
2. **Walk rule removed.** The older-box walk rule is gone, together with `lidar_conflict_speed_mps`,
   `lidar_conflict_turn_rate` and `lidar_conflict_margin_m`. After change 1 the rule could never decide,
   and with it gone the constant turn allowance no longer matters.
3. **Last-fix guard (P4).**
   - A non-assisted, non-covered `track_with_lidar` cluster more than `lidar_conflict_sep_deg` from the
     latest fix (the camera fix, or `assist_last` if newer) is refused.
   - A refusal sets no latch and does not move the gate. It logs `[CONFLICT] last-fix` once per fix.
   - The parameter `lidar_last_fix_guard` is true by default.
   - Codex had placed the guard before the memory check, which skipped the `memory-track` latch and failed
     12 tests. Claude moved it after the memory check.
4. **Give-way exclusion.** Give-way now excludes only the box being handled, matched on (t, bearing).
5. **Non-finite range.** A non-finite LiDAR range fails closed.

**Tests**
- `scripts/check.py` passes 287/287.
- Four fixtures were adjusted. Their positive controls jump 20° or more from the last camera fix (for example
  from +3° to +49°, or from +30° to +50°), so the guard now refuses them. In those parts the guard is turned
  off, with a comment. The first fixture also asserts that with the guard on the jump is refused without a
  latch.
- On the 33d4a0e node, six round-10 tests fail by assertion and one with TypeError: the old node has no
  `exclude_bearing` argument.
- The assist-chain, covered-branch and genuine-exit positive controls pass on both nodes.
- **Availability cost:** the +30° → +50° fixture, a genuine exit, is refused when no assist step followed
  it.

**E6 bag, 420 timings each** (`round10/`; harness `replay_drop2.py` records the md5 of node, controller and
harness, plus per-run `[CONFLICT] on` counts):

| Case | 026fe17 (robot day) | 33d4a0e | **e87f473** |
| --- | --- | --- | --- |
| no drop | **128 / 420** | 0 (132 runs latch) | **0** (132 runs latch) |
| last one dropped (587.70–.80) | | 0 | **0** |
| last two (587.55–.80) | | 0 | **0** |
| last three (587.38–.80) | | 0 | **0** |
| last four (587.20–.80) | | 10 | **1** (d5 p30) |
| last three plus one −17° box injected at 587.85 s (cx 460) | | **4** | **0** |

- The 026fe17 control at 420 timings reproduces T22 at 128 timings (30 %), which confirms that this sweep
  detects the failure.
- In the injected-box rows the `[CONFLICT]` counts are 0 because `replay_inject.py` does not record them.

**The remaining four-drop case (`round10/trace_e87f473_drop4_d5_p30.txt`).**
- The last camera fix is at +3.0° (587.072 s).
- At 587.85 s the scan has a return nearer than the person at +3°. `track_with_lidar` takes the
  blind_corner (covered) path, which is exempt from the guard by design, and its 40° window accepts a
  cluster at +36.7° and 1.27 m.
- **Known limit:** four missed frames, plus something nearer at the person's last bearing.

**Still open:**
- the full-twin cost of the guard;
- the read-only items (`[CONFLICT]` shown to the operator, the recovery documented);
- the −0.75 m/s reverse after a re-lock, and the E6 76.6 s non-motion;
- re-audit of round 10;
- the full motion gate.

**Full twin of e87f473 (run 47711895635): 105/110 on the baseline set, 0 contacts, 105/115 overall.**
This is below the bar of 106. The PR CI (offline-twin) passes.

| Scenario | 33d4a0e | e87f473 |
| --- | --- | --- |
| `blind_corner` | 2/5 | **0/5** |
| `fast_side_step_left` | 0/5 | 0/5 (the scenario's path runs into clutter) |
| every other scenario | 5/5 | 5/5 |

- **The last-fix guard costs `blind_corner` s0, s1, s2 and s4.** In each run it refuses exactly once:
  - s0: fix +29.8°, cluster +55.5°, age 2.69 s;
  - s1: fix +30.0°, cluster +52.0°, age 0.84 s;
  - s2: fix +27.6°, cluster +49.0°, age 0.86 s;
  - s4: fix +34.1°, cluster +57.0°, age 0.75 s.
- **These are genuine exits.** The last camera fix lies inside the edge band (|bearing| ≥ `edge_rad` =
  35 − 8 = 27°), and the cluster is on the same side and further out.
- **The P4 case is different.** There the last fix is near the centre (+2.6° to +3.0°).
- **Candidate refinement (not applied):** exempt a cluster from the guard when the latest fix is inside the
  edge band and the cluster is on the same side and further out. That would keep every P4 trace refused
  and let these exits through. It needs a new twin run and E6 sweeps.
- The summary is in `twin_full_summary_e87f473.md`.

## Round 10b: fa63212 (2026-12-07, Codex, reviewed by Claude; pushed to PR #21)

`sync_fusion_node.py` md5 7b377083…

**Change.** The last-fix guard no longer refuses an outward exit from the edge band. An exit qualifies
when:
- the latest fix bearing is at |b| ≥ `edge_rad` (27°);
- the cluster is on the same side;
- the cluster is at least as far out as the fix.

A fix near the centre (T22 / P4), a cluster on the opposite side, and a cluster coming back inward are
still refused.

**Tests.**
- `scripts/check.py` passes 290/290.
- New tests:
  - `test_last_fix_guard_allows_outward_edge_exit`, with the twin geometries +29.8° → +55.5° and
    +27.6° → +49.0°;
  - `test_last_fix_guard_still_blocks_opposite_side_and_inward_clusters`;
  - `test_last_fix_guard_boundary_uses_edge_band`.
- On e87f473 the exemption subtests and the boundary subtest fail, while the still-refused cases pass on
  both versions.
- Claude fixed two Codex fixtures that passed float bearings to `range()` (TypeError).

**E6 bag, 420 timings each** (`round10b/`, harness `round10/replay_drop2.py`):

| Case | 026fe17 | 33d4a0e | e87f473 | **fa63212** |
| --- | --- | --- | --- | --- |
| no drop | 128 | 0 | 0 | **0** (132 runs latch) |
| last one / two / three dropped | | 0 / 0 / 0 | 0 / 0 / 0 | **0 / 0 / 0** |
| last four (587.20–.80) | | 10 | 1 | **1** (d5 p30, the covered-path case) |
| three dropped + one −17° box injected | | 4 | 0 | **0** |

**Full twin (run 47714273961): 106/110 on the baseline set, 0 contacts, 106/115 overall.** This meets the
bar of 106, and the PR CI passes.
- `blind_corner` scores 1/5 (the baseline also scored 1/5). Every other baseline scenario scores 5/5.
  `fast_side_step_left` scores 0/5, from the scenario's path running into clutter.
- No `[CONFLICT] last-fix` line appears in any twin run.
- The four `blind_corner` failures were not caused by the guard. This scenario has varied between runs
  since round 5, and these logs have not been analysed.
- The summary is in `twin_full_summary_fa63212.md`.

**Known limits:**
- **Four missed frames plus a nearer return at the person's last bearing.** This is the covered path,
  which is exempt from the guard (1 of 420).
- **A person last seen in the edge band who reverses unseen for several frames** is followed outward on the
  last-seen side until the camera sees them. This is not the T22 pattern, because the camera does not see
  the person on the other side.

**Still required before a read-only run:**
- a re-audit of rounds 10 and 10b;
- `[CONFLICT]` (including `last-fix`) visible to the operator;
- the recovery documented.

**Still required before any motion:**
- a review of the −0.75 m/s reverse after a re-lock;
- the E6 76.6 s non-motion explained;
- the full motion gate.

## Independent audit of rounds 10 and 10b (fa63212), 2026-12-07

**Verdict:**
- **Read-only run with the drive physically disabled:** approve with changes.
- **Motion:** BLOCK.
- **"T22 not reproduced offline on E6 except the documented limits":** approve with changes.

**Checks the auditor ran.** `check.py` passes 290/290. The worktree is clean. The E6 bag md5 matches the
MANIFEST (9f5d58be…). The auditor's own instrumented drop-4 sweep also gives 1 of 420 (d5 p30). The probes,
the sweeps and the two mutation diffs are in `audit_r10/`.

**Correction to the round-10 and 10b sections.** The remaining drop-4 case is not "something nearer at the
person's last bearing". It is the target covering itself.
- 7 of the 420 drop-4 runs enter covered mode. In all 7, the "cover" is the person's own cluster (0.93–1.06
  m, against a last camera range of 0.95 m).
- That cluster counts as a cover only because the gate's predicted range had run out to 1.34–1.55 m.
- The `far` filter then drops the person, and the 40° window picks a side by chance: the correct side in 6
  runs and +36.7° in 1.
- Once `covered_fix` is set, the guard stays off until the next camera fix. In d5 p30 the track published
  about 35 times over 4.2 s, with single-tick jumps of about 37°.

**Findings:**
1. **High. The covered path is a self-cover hole and stays unguarded for the rest of the outage.**
   - **Candidate guard, tested only as a mutation** (`audit_r10/mut2_covered_guard.diff`): in covered mode,
     refuse a cluster more than the separation from the last camera fix when it lies against the camera's
     own last motion. That motion is the sign of the last two camera bearings, taken ≤ 1 s apart.
   - **Result:** drop-4 goes from 1 to 0 of 420, and the unit suite stays at 290/290.
   - **Not yet measured:** the twin, nodrop and drop1–3. It does nothing when there is no pair of fixes.
   - A range-based fix (`mut1_range_cover.diff`, cover < seen − 0.2) made drop-4 worse, at 6 of 420.
2. **Medium. The assist path bypasses the guard and moves its reference point.**
   - Probe U2: the camera fix is at +3°, frames are missed, and the prediction drifts to +26°. The assist
     takes an isolated cluster at +28.5° and publishes it unguarded.
   - `assist_last` (+28.5°) then lies inside the edge band, so `edge_exit` waves through any further outward
     cluster.
   - This existed before round 10. It is not exercised on E6 (0 assisted publishes above +10° in drop-4).
   - **Proposed fix:** check assist steps against the last camera fix, and never let an assist fix qualify
     for `edge_exit`.
3. **Medium. Evidence.**
   - The inject sweeps have no code md5 and no `[CONFLICT]` counts, because `replay_inject.py` does not
     stamp them.
   - The bag md5 and the parameters are not in the sweep JSONs.
   - The recorded node md5s are of the CRLF working copy. For fa63212 the working copy is 7b377083… and the
     git blob is c69f086b….
   - Neither `edge_exit` nor covered-mode entry is logged, so the twin cannot show how often the exemption
     fires.
   - The four blind_corner failures have not been analysed.
4. **Low.** `test_unconfirmed_newest_box_does_not_demote_robot_day_conflict` already passes on 33d4a0e. The
   test that actually covers finding 1 is `test_unconfirmed_newest_box_does_not_demote_older_usable_conflict`,
   together with the inject sweep.
5. **Low.** `edge_rad` is not validated. With `lidar_edge_deg ≥ hfov/2` it becomes negative, and
   `edge_exit` then exempts any outward jump on the same side. The constructor should require
   `0 < edge_rad`.
6. **Low.**
   - `last_fix_guard_logged` is keyed on the fix time only, so a second refusal for the same fix is silent.
   - `round10/patch2.py` wraps `_rejected_box_conflicts` without `exclude_bearing`, which affects only the
     tracing harness.
7. **Low.** `ros2_yolo_live.py` publishes one message per box with its own timestamp. Two boxes from one
   image can therefore confirm each other. This fails closed and costs availability only.

**Answers:**
- **Round-9 finding 1 is closed.** A 20,000-case fuzz test found 0 mismatches against the spec, and adding a
  box never removed a conflict.
- **Removing the walk rule** makes blocking strictly stronger than in round 9. The twin shows no measured
  cost.
- **No crash paths were found.**
- **The four adjusted fixtures** still test what they claim.

**Required before a read-only run:**
- the drive physically disabled, and `follow_allowed` not remapped;
- `[CONFLICT]` (on and last-fix) shown to the operator;
- log lines for `edge_exit` and for covered-mode entry;
- the recovery documented;
- `edge_rad` validation.

**Required before motion:**
- finding 1 closed, measured with the twin, E6 nodrop/drop1–4 and the inject sweeps;
- finding 2 closed or bounded;
- hashes in the inject sweeps;
- the −0.75 m/s reverse reviewed;
- the E6 76.6 s non-motion explained;
- the full `MOTOR_TRANSPORT_GATE`: E-stop tested, wheels raised, operator confirmations, and the RS485 manual
  matched to the drive revision.

## Round 11 (3fe7611, local): covered-motion and assist-step guards

**Code** (PR #21 branch `codex/robot/t22-edge-track`, on fa63212; Codex brief, Claude review):
- **Covered mode (audit finding 1).** The node remembers the previous camera bearing when two accepted fixes
  are at most 1.0 s apart. In covered mode, a non-assisted cluster more than `lidar_conflict_sep` from the
  last camera bearing is refused when it lies against the camera's last motion. There is no latch. With
  only one fix in the last second, covered mode stays unguarded, which is a known limit.
- **Assist step (finding 2).** `assist_with_lidar` refuses a cluster more than `lidar_conflict_sep` from the
  latest fix (camera, or assist if newer). There is no latch. An assist fix no longer qualifies for the
  `edge_exit` exemption.
- **Finding 5.** `lidar_edge_deg` is validated: `0 < edge_rad < hfov/2`, else `ValueError`.
- **Finding 6.** Once-per-fix logs are keyed on (fix, side). New info lines: `[CONFLICT] covered-motion`,
  `[CONFLICT] assist-jump`, `[CONFLICT] edge-exit allowed` and `[COVER] on`.
- **Finding 4.** The robot-day demotion test now uses an extra box at 0 deg. The +35 deg box Codex chose
  did not contradict the +28 deg track. The 0 deg box fails on 33d4a0e and passes on e87f473, fa63212 and
  3fe7611.
- **Review.** Four of Codex's new tests failed on their fixtures, not on the node:
  - a gate range outside the lock range;
  - a cluster narrower than 0.15 m;
  - a time inside `lidar_track_after_s`;
  - the `person()` range.

  I fixed them. The assist-chain test now runs to -32 deg, so its last two steps need the assist
  reference. A mutation that drops `assist_last` from the step guard fails it.
- **Suite.** `scripts/check.py` passes 298/298. The discriminating new tests fail on fa63212 (5 tests, 7
  subtest failures).

**E6 sweeps** use the `round11/replay3.py` and `sweep3.py` harness. It is round 10's drop and inject
harness, plus per-run log kinds and md5s. The md5 of the LF-normalised code equals the md5 of the git blob,
and the bag md5, params and sweep md5 are stamped in every summary.

| Case | Wrong turns /420 | Runs with `[CONFLICT] on` | Synced total (r10b fa63212) |
| --- | --- | --- | --- |
| nodrop | 0 | 132 | 78555 (79122) |
| drop1 | 0 | 132 | 78627 (78671) |
| drop2 | 0 | 132 | 78114 (78114) |
| drop3 | 0 | 129 | 76004 (76684) |
| drop4 | **0** (r10b: 1) | 118 | 72813 (72806) |
| drop3 + inject cx 460 | 0 | 133 | 76870 (77939) |

**Stamps:**

| Item | md5 |
| --- | --- |
| Code, LF (blob) | 0caed726461bf8c88f5ac079a000d36e |
| Code, working copy | 006515557f237e31be59fca1a2af6efb |
| follow_stop, LF | 1cfbb0939b3bd11d507d5c7f43e4af09 |
| Harness | 5988558465f0515c9ed1fa11e070687e |
| Sweep script | 694b6206c7f1d429b9a72b03e6ee45e3 |
| Bag `_0.db3` | 9f5d58be8d9a8f9653c3c7001a3607e5 |

The md5 is consistent across all 420 runs of every sweep.

**Log kinds (runs with at least one line):**
- **drop4:** `covered-motion` fires in 1 run, d5 p30, which is the run that turned wrong on fa63212. `[COVER] on`
  fires in 7 runs.
- **`assist-jump`:**

  | Case | Runs |
  | --- | --- |
  | nodrop | 42 |
  | drop1 | 1 |
  | drop2 | 0 |
  | drop3 | 19 |
  | drop4 | 7 |
  | inject | 57 |
- **`edge-exit allowed`:** fires in 20 nodrop runs.

**Open.**
- **Cost on E6.**
  - Synced output drops by up to 1.4% (inject) and by 0.7% with no drop.
  - The `assist-jump` refusals in 42 runs with no drop are not yet analysed.
  - Each refusal is an assist the old code would have taken. Whether any of them was the person is
    unchecked.
- **Twin.** Not run yet: the bar is >= 106/110 with 0 contacts.
- **Known limits:**
  - covered mode with one recent fix is unguarded;
  - a chain of steps of 20 deg or less can still walk onto a bystander;
  - the latch and the -0.75 m/s reverse are unreviewed.
- **Motion.** Still blocked.

### Round 11 twin (3fe7611): 105/110, 0 contacts, below the 106 bar

GitHub Actions run 47728281348 on `claude/twin-full/t22-3fe7611` (3fe7611 + c199129 = 5e56c5b), seeds 0-4.
Rows and summary are in `twin_full_rows_3fe7611.json` and `twin_full_summary_3fe7611.md`.

| Run | fa63212 | 3fe7611 |
| --- | --- | --- |
| blind_corner | 1/5 | 2/5 (s1 and s2 now pass) |
| side_step s2 | pass (view 0.974) | **FAIL** (view 0.889) |
| pass_by s3 | pass (view 1.0) | **FAIL** (view 0.88) |

- **side_step s2 is the assist-step guard refusing the target.**
  - The person side-stepped from 3 deg to 30.7 deg between 6.0 and 6.4 s.
  - `[CONFLICT] assist-jump cluster=23.5deg fix=2.5deg` refused that cluster. It was the target: one step of
    21 deg, over the 20 deg limit.
  - The robot stood still from 7.0 to 9.6 s while the target walked out to 2 m, and the camera reacquired it
    at 9.8 s.
  - So the 20 deg-per-step limit is tighter than a real fast side step, and finding 2's +3 -> +28.5 deg probe
    (25.5 deg) is too close to it to separate by angle alone.
- **pass_by s3 has no guard line at all**: no covered-motion, assist-jump, last-fix or edge-exit line, so no
  refusal. Its view share was 0.906-1.0 over the earlier twin runs, near the bar. This failure is not
  attributed to round 11, but it is not shown to be noise either.

**E6 without the assist-step guard** (`round11/variant_no_assist_step/`, variant node md5 LF e88ed442, offline
only):

| Case | Wrong /420 | Synced: variant (3fe7611, fa63212) |
| --- | --- | --- |
| nodrop | 0 | 78855 (78555, 79122) |
| drop3 | 0 | 76684 (76004, 76684) |
| drop4 | 0 | 72813 (72813, 72806) |
| drop3 + inject 460 | 0 | 77856 (76870, 77939) |

The E6 wrong-turn result does not depend on the assist-step guard. The guard took nothing off the wrong
turns, and cost about 0.4-1.3% of synced output. The covered-motion guard alone closes drop4 d5 p30.

## Round 11b (1cf69aa): assist-step guard removed

**Code** (PR #21, pushed): the round-11 assist-step guard is removed and a comment says why. Everything else
from round 11 stays:
- the covered-motion guard;
- `edge_exit` for camera fixes only;
- `edge_rad` validation;
- the logs.

**Tests:**
- `test_assist_takes_a_fast_side_step_but_its_fix_never_waives_the_edge_guard`: the probe's +28.5 deg assist
  is taken, and a later +55 deg cluster is refused with `last-fix source=assist`.
- `test_assist_accepts_a_21_degree_side_step`.

Both fail on 3fe7611. A mutation that lets an assist fix waive the edge guard fails 2 tests. Codex's tests
passed on the first run. `scripts/check.py` passes 299/299.

**E6** (`round11b/`, LF md5 66ea345c, md5 consistent across every run): 0/420 wrong turns in all six cases.

| Case | Synced |
| --- | --- |
| nodrop | 78855 |
| drop1 | 78671 |
| drop2 | 78114 |
| drop3 | 76684 |
| drop4 | 72813 |
| inject | 77856 |

`covered-motion` fires only in drop4 d5 p30.

### Round 11b twin (1cf69aa): 105/110, 0 contacts, below the 106 bar

Run 47737316027 on `claude/twin-full/t22-1cf69aa` (c111878). Rows and summary are in
`twin_full_rows_1cf69aa.json` and `twin_full_summary_1cf69aa.md`.
- `side_step` s2 passes again.
- `blind_corner` is 1/5 (s0).
- `zigzag` s0 fails: gap 3.886 m, view 0.247. It is the first `zigzag` failure in 11 full-twin runs; every
  earlier run passed with view >= 0.985.

**zigzag s0 is a false memory-track latch on the target's own box.**
- The target swung from -14 deg (9.0 s) to +28 deg (9.6 s), +48 deg (9.9 s) and +59 deg (10.2 s).
- The LiDAR track held it correctly at 48.5 deg.
- The memory check found the target's own earlier box at 20 deg: non-finite range, age 0.271 s, `newest=1`.
  It latched `[CONFLICT] on reason=memory-track ... d=0.304m`.
- The robot stopped, and the target walked out to 2.4 m at 60-80 deg, outside the image.
- The latch clears only on an accepted camera fix, so it never cleared.

There is no round-11/11b line in this run (no covered-motion, last-fix or edge-exit line). The latch rule is
round 10's: the walk allowance was removed in e87f473. Round 11b did not add it. It is a timing-dependent
cost of that rule that the earlier twin runs did not hit.

**The twin is not deterministic.** The same scenario and seed vary between runs whose code differences
cannot touch them. For example, `straight_s0` publishes 252-272 messages across versions. So `blind_corner`
passes move between seeds from run to run:

| Version | blind_corner seeds passed |
| --- | --- |
| bddb041 | s0, s3, s4 |
| ba53ed2 | none |
| 3fe7611 | s1, s2 |
| 1cf69aa | s0 |

A single 105 vs 106 is within that noise.

### Round 11b twin, attempt 2 (same commit): 106/110, 0 contacts, meets the bar

This is run 47737316027 attempt 2: the same workflow on the same commit (c111878 = 1cf69aa + c199129). Rows
and summary are in `twin_full_rows_1cf69aa_attempt2.json` and `twin_full_summary_1cf69aa_attempt2.md`.

**Noise between two attempts of identical code:**
- 114 of 115 runs published a different number of messages.
- Three runs changed result:

  | Run | Attempt 1 (view) | Attempt 2 (view) |
  | --- | --- | --- |
  | `zigzag` s0 | FAIL (0.247) | pass (0.974) |
  | `blind_corner` s4 | FAIL (0.469) | pass (0.904) |
  | `blind_corner` s0 | pass (0.911) | FAIL (0.336) |

The twin is not deterministic, so a single full-twin run cannot separate 105 from 106. The `zigzag` s0
false memory-track latch in attempt 1 is a real mechanism, with its logs and ground truth recorded above, but
it is timing-dependent. It did not recur here. It stays open as a known cost of the round-10 memory rule: the
latch clears only on a camera fix, so a target that has left the image is lost.

**Round 11b standing:**

| Check | Result |
| --- | --- |
| E6, all six cases | 0/420 wrong turns |
| Twin, attempt 1 | 105/110, 0 contacts |
| Twin, attempt 2 | 106/110, 0 contacts |

Still open, before motion:
- an audit of rounds 11 and 11b;
- the memory-latch recovery for a target outside the image;
- the single-fix covered limit;
- the -0.75 m/s reverse;
- the E6 76.6 s non-motion;
- the full `MOTOR_TRANSPORT_GATE`.

Motion is still blocked.

## Independent audit of rounds 11 and 11b (1cf69aa), 2026-12-07

Full report and every probe, mutation and re-run are in `audit_r11/AUDIT.md`. The auditor (safety-auditor)
worked offline. It edited nothing tracked and committed nothing.

**Verdict:**
- **Read-only run with the drive physically disabled:** approve with changes. The changes are logging,
  recording and an operator procedure.
- **Motion:** BLOCK.

**Checks the auditor ran:**
- **Suite:** `check.py` passes 299/299 at 1cf69aa.
- **New tests against the parent commits:** they fail on fa63212 (7 failures in 5 tests) and on 3fe7611 (2),
  all by assertion.
- **Stamps:** all code, harness and bag md5s equal the git blobs and the MANIFEST.
- **E6 sweeps reproduced:** the auditor re-ran drop4 and nodrop at 1cf69aa (420 runs each). Both match the
  committed JSONs exactly, with 0 differing fields. Round-10 finding 3 (evidence stamps) is closed.

**Findings:**
1. **High, blocks motion. The covered-motion guard closes the d5 p30 timing, not the self-cover hole.**
   - The person's own return still counts as a cover.
   - With the camera's last motion reversed, the same +36.7 deg cluster publishes. Clusters on the
     with-motion side publish out to +60 deg with no log line.
   - The motion sign is mostly pixel noise: 3987 of 7231 consecutive E6 fix pairs differ by less than 1 deg.
   - The "single fix" limit is reached on E6: 27 of the 34 inject runs that enter covered mode have no
     previous bearing.
   - Mutation M1 (the previous bearing is never recorded) passes all 299 tests and makes drop4 d5 p30 wrong
     again.
2. **High, blocks motion (acceptable for read-only). The assist is effectively unbounded after a gap.**
   - On nodrop, 42/420 runs take assist steps larger than 20 deg. All of them are outside the camera view.
   - That gives 839 assisted publishes, 693 of them more than 90 deg off centre, up to 4.98 s after the
     camera fix.
   - The walking-speed check bounds nothing after about 1 s.
   - Probe U2 publishes a +28.5 deg turn for a target at -22 deg, plus 39 more publishes over 3.9 s.
   - The E6 wrong-turn rule cannot see this, because it needs a camera box within 0.3 s.
3. **Medium, blocks motion. No test drives the previous-bearing bookkeeping.** Mutations M1 (bearing never
   recorded), M2 (no 1.0 s window) and M4 (`<= 0` becomes `< 0`) each pass 299/299.
4. **Medium. A stationary camera refuses a legitimate covered exit on both sides.**
   - A refused cluster near the prediction hides a valid one: 0 publishes over 4.7 s.
   - This fails closed and ends at the 5 s limit.
   - The twin never enters covered mode, so it never measures this.
5. **Medium, blocks motion. The zigzag s0 false memory-track latch is confirmed.**
   - The command was zero from 9.6 s to the end, and the target walked out to 4.09 m.
   - Only an accepted camera box clears the latch.
6. **Medium. Evidence.**
   - The zigzag s0 logs lived only in the scratchpad. They are now copied, with md5s, to
     `audit_r11/twin_zigzag_s0_1cf69aa_attempt1/`.
   - The "twin noise" argument is sound for 105 vs 106. It does not cover the covered guard, which the twin
     never exercises, or the latch rate.
7. **Low. Logs.**
   - Allowances share the `[CONFLICT]` prefix.
   - There is no `[COVER] off` line.
   - The once-only sets are never pruned.
   - No crash paths were found.
8. **Low. Correct as built.**
   - The `edge_exit` source is correct, and the camera fix wins a tie.
   - `prev_camera_bearing` is set in one place and is cleared on lock-on, unlock and reacquire.
   - Exactly 1.0 s comes out as None because of floating point, which is immaterial.

**Claude's verification (independent re-runs):**
- **M1 reproduced:** a fresh `git archive` of 1cf69aa with the one-line M1 change passes `check.py` 299/299.
- **E6 drop4 d5 p30 with `round11/replay3.py`:**
  - the mutant gives 3 wrong-direction commands (t = 587.85, 587.95 and 588.05; bearing -30.5 deg; wz +0.8);
  - unmutated 1cf69aa gives 0, with `[CONFLICT] covered-motion cluster=36.7deg fix=3.0deg prev=9.3deg`.
- **Probe reproduced:** `audit_r11/probe_r11.py`, re-run on a clean 1cf69aa export, reproduces
  `probe_r11_1cf69aa.txt` byte for byte (after CR stripping).
- **zigzag copies:** all six files match `MD5SUMS.txt`.

**Required before a read-only run:**
- the drive physically disabled, and `follow_allowed` not remapped;
- the `[CONFLICT]` and `[COVER]` lines shown to the operator, with only `on/off` marked as a latch;
- recording of `/scan`, the centroid topics, `/yolo_frame`, `/synced_target` and `/cmd_vel`;
- a written latch recovery procedure.

**Required before motion:**
- Finding 1 fixed: a fallback or deadband when the camera's motion is unknown, plus a speed bound and the
  cover test. Measure it on E6 (all cases) and on a twin scenario that enters covered mode.
- Finding 2 bounded by reference age, field of view and duration, with an out-of-view measure in the
  harness.
- Tests that kill mutations M1, M2 and M4.
- A decision on finding 4.
- The latch rate over at least 3 twin attempts, and an identity-gated release.
- The twin judged on per-scenario rates.
- The -0.75 m/s reverse reviewed.
- The E6 76.6 s non-motion explained.
- The full `MOTOR_TRANSPORT_GATE`.

Motion is still blocked.

## Round 12 (db0cc7b, local, not pushed): audit-r11 findings 1-4

**Code** (PR #21 branch `codex/robot/t22-edge-track`, on 1cf69aa). Codex wrote it to the brief in
`round12/codex_brief_round12.md`, and Claude reviewed it.

1. **Covered mode filters before it chooses (findings 1 and 4).**
   - The camera's motion is "known" only when two accepted fixes are at most 1.0 s apart and at least
     `lidar_covered_motion_deadband_deg` (2.0) apart. Otherwise it is unknown.
   - Candidates are filtered before `lidar_track`. A cluster is kept when it is within
     `lidar_conflict_sep` of the last camera bearing, or on the forward side of a known motion. A refused
     cluster can therefore no longer hide a valid one.
   - The old post-selection guard is removed.
   - `[CONFLICT] covered-motion ... motion=known|unknown` logs once per (fix, side).
2. **Covered speed bound.** A covered cluster farther than `1.5 m/s * age + 0.15 m` from the last camera
   position is refused. It logs `[CONFLICT] covered-speed`, with no latch.
3. **Out-of-view limits (finding 2).**
   - The reference age of the assist speed check is capped by `lidar_assist_ref_max_s` (0.5).
   - LiDAR-only following beyond the image (more than `hfov/2`) stops after `lidar_out_of_view_max_s`
     (2.0 s) or beyond `lidar_max_bearing_deg` (90). This applies in both the assist and the track.
   - It logs `[LIDAR] out-of-view stop ... reason=age|bearing`. There is no latch and the gate is not moved.
4. **Tests (finding 3).** The covered tests now make their camera fixes through `try_sync_from_yolo`.

**Review.**
- 11 of Codex's new tests failed on their fixtures, not on the node:
  - the setup fixes published;
  - the person's front range set `seen` to 0.75 m;
  - there was no cover point in the stationary case;
  - the clusters were narrower than 0.15 m;
  - a gate was never locked;
  - `scan()` covers only ±90°.
- I fixed them and added `test_refused_cluster_nearer_the_prediction_no_longer_hides_a_valid_one`.
- `scripts/check.py` passes 307/307.
- The new tests fail on 1cf69aa (20 failures, 1 error).
- **Mutations** (`round12/mutations/`): all 8 are killed, each failing at least one test.
  - M1: previous bearing never set (6 tests and 1 error);
  - M2: no 1.0 s window;
  - no deadband;
  - no covered filter;
  - no covered-speed bound;
  - no out-of-view stop;
  - out-of-view stop in the assist only;
  - no reference-age cap. This one first survived because its probe was refused for another reason, so I
    fixed the probe and added a positive control.
- The auditor's M4 (`<= 0`) no longer exists, because the deadband filter replaced the sign product.

**E6 sweeps** use the new `round12/replay4.py` and `sweep4.py` harness: replay3/sweep3 plus an
out-of-view measure.
- **Blind turns** are turn commands with no camera box within 0.3 s, which the E6 wrong-turn rule cannot
  judge.
- **Edge publishes** are synced messages at the image-edge column, meaning LiDAR-only with the target out of
  view.
- **Max gap** is the longest time a turn was commanded after the last camera box.

**Stamps:**

| Item | md5 |
| --- | --- |
| Node, LF (= git blob) | 02e80e33f55c44af760c3adbe86694e5 |
| Harness | 042c0fedee89010abc53bd7572f8f175 |
| Sweep script | fafd5d2eab34c39031f25ed8760d4052 |
| Bag | 9f5d58be8d9a8f9653c3c7001a3607e5 |

The md5 is consistent across every run.

| Case | Wrong /420 | Synced | Blind turns | Edge publishes | Max gap (s) |
| --- | --- | --- | --- | --- | --- |
| nodrop | 0 | 68496 | 2524 | 2387 | 2.08 |
| drop1 | 0 | 68338 | 2614 | 2914 | 1.20 |
| drop2 | 0 | 68424 | 2601 | 3466 | 1.20 |
| drop3 | 0 | 68672 | 2249 | 3084 | 1.39 |
| drop4 | 0 | 67618 | 1515 | 2075 | 2.63 |
| drop3 + inject 460 | 0 | 68893 | 2473 | 3210 | 1.79 |

**Baseline 1cf69aa on the same harness** (`round12/baseline_1cf69aa/`). Its wrong turns, synced totals and
`[CONFLICT] on` counts match the committed round-11b sweeps.

| Case | Synced | Blind turns | Edge publishes | Max gap (s) |
| --- | --- | --- | --- | --- |
| nodrop | 78855 -> 68496 (-10359) | 13151 -> 2524 | 12746 -> 2387 (-10359) | 5.10 -> 2.08 |
| drop4 | 72813 -> 67618 (-5195) | 6712 -> 1515 | 7270 -> 2075 (-5195) | 4.29 -> 2.63 |

- **Every synced message removed is an edge publish.** Synced output inside the image is unchanged.
- **Blind turns fall by 77-81%.**
- **Max gap over 2.0 s.** The gap is measured from the last bag box, not from the node's last *accepted*
  fix, and the controller holds its last command briefly, so a value above 2.0 s does not mean the 2.0 s
  limit was broken.

**Log kinds (runs with at least one line):**
- **out-of-view stop:** 269-292 runs per case.
- **inject:**
  - covered-motion in 27 runs, the unknown-motion single-fix entries that 1cf69aa left unguarded;
  - covered-speed in 15 runs;
  - `[COVER] on` in 34 runs.
- **drop4:** covered-motion only in d5 p30.

**Not known yet.**
- **Whether the removed out-of-view chains were the person.** E6 has no camera ground truth there, so it
  cannot say whether the 2.0 s stop costs real following.
- **The twin** has to measure that cost, and the bar is >= 106/110 with 0 contacts. It has not been run on
  db0cc7b, and db0cc7b is not pushed.

Motion is still blocked: the latch, the -0.75 m/s reverse, the E6 76.6 s non-motion and `MOTOR_TRANSPORT_GATE`
are all still open.

### Round 12 twin (db0cc7b): 105/110, 0 contacts, below the 106 bar

GitHub Actions run 48965764105 on `claude/twin-full/t22-db0cc7b` (db0cc7b + c199129 = 58c7f01), seeds 0-4.
db0cc7b is now pushed to PR #21. Rows and summary are in `twin_full_rows_db0cc7b.json` and
`twin_full_summary_db0cc7b.md`.

| Run | 1cf69aa attempt 1 / 2 | db0cc7b |
| --- | --- | --- |
| blind_corner | 1/5 (s0) / 1/5 (s4) | 1/5 (s4) |
| pass_by s1 | pass (0.974) / pass (1.0) | **FAIL** (view 0.864, gap 0.546) |
| zigzag, side_step | 5/5 | 5/5 |

**Round-12 lines in the twin.** Out of 115 runs:
- `out-of-view stop` fires in 2 runs, both failures: blind_corner s1 and s3;
- `covered-motion` and `covered-speed` fire in 0;
- `[COVER] on` fires in 1.

So, as the r11 audit said, the twin hardly exercises covered mode.

- **blind_corner s1 is a real cost of the 2.0 s out-of-view limit.**
  - The edge exit was allowed at 53.5 deg. The LiDAR then followed the real target, which ground truth puts
    at 54.8 deg, 1.17 m, at t = 14.0.
  - At age 2.08 s, `[LIDAR] out-of-view stop bearing=59.0deg` stopped it while the target was coming back
    toward the image (43.8 -> 35.3 deg).
  - The robot stood still from 14.5 to 16.5 s until the camera reacquired. The run ended with gap 0.519 m
    and view 0.841, just under the bar.
  - s1 also failed on both 1cf69aa attempts and on fa63212. It passed on 3fe7611 and b6d1862.
- **blind_corner s3 is not caused by round 12.**
  - The round-10 `last-fix` guard refused the target at 58.5 deg (fix 20.4 deg) after 2.0 s.
  - The robot was already stationary from about 12 s, while the target walked out to 3.1 m at 72 deg.
  - The out-of-view stop came 0.1 s after the refusal.
  - s3 failed on both 1cf69aa attempts as well.
- **pass_by s1 is not attributed.**
  - It is the first pass_by s1 failure in 13 full-twin runs.
  - It has no round-12 line.
  - Ground truth keeps the target inside the image (at most 27 deg), with a camera fix almost every tick.
  - So none of the round-12 paths is active:
    - covered mode needs a cover;
    - the out-of-view limits need more than 35 deg;
    - the reference-age cap binds only after a gap of more than 0.5 s with no fix.
  - Against 1cf69aa attempt 2, the trajectories already differ by t = 6 s (target -3.2 vs -1 deg), before
    any LiDAR-only period. That is consistent with the twin's run-to-run noise (114/115 runs differed
    between two identical 1cf69aa attempts), but this one run cannot prove it.

**Standing.**
- E6 is 0/420 in all six cases.
- The twin is 105/110 with 0 contacts in one attempt. A single run cannot separate 105 from 106 (see the
  1cf69aa attempts).
- The one cost attributable to round 12 is the 2.0 s out-of-view stop on a real target in blind_corner s1.
  Options are a longer limit, or resetting the age while the LiDAR track stays continuous and in range.

Motion is still blocked.

### Round 12 twin, attempt 2 (same commit): 106/110, 0 contacts, meets the bar

Run 48965764105 attempt 2, the same commit as attempt 1 (58c7f01 = db0cc7b + c199129). Rows and summary are in
`twin_full_rows_db0cc7b_attempt2.json` and `twin_full_summary_db0cc7b_attempt2.md`. The run itself succeeded.
The local `gh run watch` wrapper exited with code 4 and no output, so the result was collected later.

111 of 115 runs published a different number of messages. Three runs changed result:

| Run | Attempt 1 (view) | Attempt 2 (view) |
| --- | --- | --- |
| pass_by s1 | FAIL (0.864) | pass (1.0) |
| blind_corner s2 | FAIL (0.317) | pass (0.908) |
| blind_corner s4 | pass (0.926) | FAIL (0.465) |

- **pass_by s1 did not recur**, which supports run-to-run variation as its cause.
- **The out-of-view stop in blind_corner s1 did recur.**

  | Attempt | Stop line | Stopped while the target was out of the image | View | Gap |
  | --- | --- | --- | --- | --- |
  | 1 | 59.0 deg, age 2.08 s | 2.1 s | 0.841 | 0.519 m |
  | 2 | 60.5 deg, age 2.07 s | 2.1 s | 0.834 | 0.512 m |

  The logs and ground truth of both are in `round12/twin_blind_corner_s1_attempt1/` and `_attempt2/`.
- **Correction to the attempt-1 section.** It notes that s1 also failed on both 1cf69aa attempts. Those were a
  different failure: the target was lost (view 0.465 and 0.446, gap 2.9 m). On db0cc7b the robot follows the
  exit, stops for about 2 s, then reacquires. Earlier blind_corner passes have view 0.90-0.926, so without the
  stop s1 would probably have passed. That is an inference, not a measurement.
- **blind_corner s2 also hit the stop** (45.0 deg, age 2.01 s) and still passed.
- **The common blind_corner failure is unchanged**: the robot stands still for 14-18 s while the target is out
  of the image (attempt 1: s0, s2, s3; attempt 2: s0, s3, s4). No out-of-view stop is logged in the attempt-2
  ones.
- **side_step s3** latched `[CONFLICT] on reason=edge` and cleared it 0.5 s later on a camera fix. It passed.
- `covered-motion` and `covered-speed` fire in 0 runs again, so the twin still does not test them.

| Version | Attempt 1 | Attempt 2 |
| --- | --- | --- |
| 1cf69aa | 105/110 | 106/110 |
| db0cc7b | 105/110 | 106/110 |

The totals show no regression from round 12, within the twin's noise. The 2.0 s limit has a repeatable cost in
blind_corner s1. The r11 audit asks for at least 3 attempts before motion, and this is the second.

Motion is still blocked.

## Round 13 (4e17875): follow past 2.0 s out of view only on a closing LiDAR chain, hard cap 3.5 s

The commit is local on `codex/robot/t22-edge-track`, not pushed. Node LF md5 cc1dadd63b21de28de85863d4d487c1f. The
brief is in `round13/codex_brief_round13.md`.

**Change.** Up to 2.0 s after the last camera fix nothing changes. From 2.0 to 3.5 s the node keeps following
outside the image only if the LiDAR track is continuous (no scan gap over 0.3 s), stays on the same side, moves no
faster than the walking bound, and its bearing has closed on the image by at least 3 deg over 0.5 s. After 3.5 s it
always stops. New parameters: `lidar_out_of_view_hard_max_s` 3.5 and `lidar_out_of_view_closing_deg` 3.0.

**Review.** Codex's version had one defect: the first tick that qualified was refused and logged a false stop.
Fixed. `scripts/check.py` passes 319/319. All 13 mutations are killed, that defect among them
(`round13/mutations/summary.txt`).

**E6: 0/420 wrong turns in all six cases, and every one of the 2520 rows equals round 12.** The extension did not
fire in any E6 run. E6 therefore shows that nothing else changed. It says nothing about whether the extension is safe.

**Local twin, all 23 scenarios, seeds 0-4, 5 attempts (575 runs), paired with round 12.** This is the ROS-free
runner of Twin Studio (3105b2b, branch `claude/dreamy-keller-13b8be`, not pushed), not the CI twin. Use it for
screening only. The same attempt number gives both versions the same message timing. The round-12 control runs
repeat exactly (25/25).

| | Round 12 | Round 13 |
| --- | --- | --- |
| Passed | 528/575 | 528/575 |
| Contacts | 0 | 0 |
| blind_corner passed | 5/25 | 5/25 |

- 568 of 575 runs give the same final gap and view share. The other 7 are the runs where the extension fired, all
  in blind_corner. No run changed between pass and fail.
- It brought two failing runs close to the 0.9 view bar: s0 attempt 4 from 0.819 to 0.893, and s4 attempt 1 from
  0.871 to 0.893.

**The main blind_corner failure is a different one.** In 17 of 25 runs the robot loses the target for good (gap over
2 m), the same 17 in both versions. 13 of them never log an out-of-view stop; the other 4 stop with `detail=gap`. Two of the 13
were traced tick by tick (s0 attempt 1, s1 attempt 5). In both the target was still inside the image, at about 9-20
deg, when the camera boxes and the synced target stopped, with the undetected bystander standing at the corner. The
robot stood still and the target walked away. Standing still is the safe outcome, but no out-of-view limit can fix
it. The other 11 were not traced.

**Limits.**

- Closing is measured in the robot's frame, so the robot's own turn also closes a stationary person or post. The
  condition shows that the camera will soon see the cluster, not that the cluster is the target. The cap and the
  continuity with the earlier track are what bound the risk.
- The extension has been exercised only by unit tests and by 7 simulated runs. In all 7 it followed the real target:
  when it started, the LiDAR bearing was within 3 deg of the target's true bearing, and the camera then got the
  target back. The bystander was 0.82-0.96 m from the target at that moment but 95-107 deg to the side, outside the
  90 deg bearing limit. So no run tests a second person on the path between the target and the image.
- Not yet run: the CI twin on 4e17875, and an independent audit of rounds 12 and 13.

The bag reader had to be replaced for these runs; see `round13/bag_reader/README.md`.

Motion is still blocked.

### Round 13 twin on CI (4e17875): 108/110, 0 contacts, meets the bar

Run 49866847972, branch `claude/twin-full/t22-4e17875`, commit 4ac09e3 (4e17875 + c199129). Rows and summary:
`twin_full_rows_4e17875.json`, `twin_full_summary_4e17875.md`. 4e17875 is now pushed to PR #21 (draft).

| | Round 12, attempt 1 | Round 12, attempt 2 | Round 13 |
| --- | --- | --- | --- |
| Baseline set | 105/110 | 106/110 | 108/110 |
| blind_corner | 1/5 | 1/5 | 3/5 |
| Contacts | 0 | 0 | 0 |

- **This is the highest total so far, from one attempt.** blind_corner varies from 0 to 2 of 5 between attempts of
  identical round-12 code in the local runner, so 3/5 alone does not prove an improvement.
- **The extension fired in three runs, blind_corner s0, s3 and s4, and all three passed.** It started at 50, 44 and 46
  deg. The target's true bearing was passing through those values at that time, and the bystander was at 99-103 deg.
  No out-of-view stop was logged in any run. s0 passed on the view bar with no margin (0.900 against 0.9).
- `covered-motion` and `covered-speed` again fired in 0 runs.

**The two blind_corner failures are stops on the real target, by older guards.**

- s2: the robot was turning towards the target (true 56-51 deg, 1.1 m) when the conflict latch fired on a camera box at
  -21.7 deg and 7.13 m. The target was outside the image and the bystander is never detected, so the box was one of
  the simulator's false detections. The robot stopped and lost the target (gap 2.5 m).
- s1: the round-10 last-fix guard refused the cluster at 47 deg (fix 25.9 deg, 0.57 s old) when the target was at about
  46 deg. The robot stood still. The latch then fired on a false box at 6.59 m.

**How common the far-box latch is.** A latch line with a finite box range of 3 m or more:

| Data | Runs with such a latch |
| --- | --- |
| CI round 12, attempts 1 and 2 | 0/115 and 1/115 |
| CI round 13 | 2/115 |
| Local round 13 | 13/575, of which 9 ended more than 2 m from the target |
| E6 round 13, all six cases | 0 of 798 latches |

In E6 every finite box range at a latch is 0.80-2.85 m, but 354 of the 798 latches have range `inf`, a box with no
LiDAR return. So a latch that ignores a box with a finite range far beyond the track would leave E6 as it is, while
one that ignores `inf` would not. That is a candidate for a next round, not a result. In the 9 local runs it was not
checked whether the latch came before or after the loss. The false detection rate in the twin (3 % of frames) is the
simulator's assumption, not a field measurement.

Correction: the Twin Studio commit called 3105b2b above was amended before its push and is 333be6e (PR #23). The
diff between them moves the local path of round 13 out of `code_versions.json`; `runner/local_twin.py` and
`runner/rosless.py`, which made the runs above, are unchanged.

Motion is still blocked: no independent audit of rounds 12 and 13, and one CI attempt on this code.

## Round 14 (10e49a0, local commit, NOT pushed to PR #21): HOLD

Change: a camera box farther than the predicted range + 1.5 m needs a second rejected box (0.5 s, 20 deg) before the `edge` latch. Written and reviewed by Claude, because Codex had hit its usage limit before it changed a file.

| Check | Result |
| --- | --- |
| `scripts/check.py` | 326/326, 11/11 mutations killed |
| E6 nodrop | 0/420 wrong; the other five cases were still running when this was written |
| Local twin, 575 runs | 530 pass (round 13: 528), 0 contacts; 566 runs identical to round 13 |
| CI twin, 3 attempts | 104, 105, 107 of 110, 0 contacts; **two of three are below the 106 bar** |

**What it fixes (local twin).** A far box waited in 14 runs. In 5 the robot was following the target when round 13 latched and lost it for good; on round 14 all 5 end 0.53-0.54 m from the target, 2 of them pass. In 4 the target had been lost 0.8-3.1 s earlier, so round 14 cannot help.

**What it makes worse (CI attempt a, `side_step` s2).** The far box (-20.2 deg, 9.25 m) came when the target was about 46 deg left at 1.1 m. Round 13 code latches and stops there. Round 14 went on with a LiDAR track at 1.98-1.47 m while the target was at 1.06-0.86 m, so it was following something else. It drove at up to 0.84 m/s commanded and turned left past the target: 0.5 s turning away from it, up to 40 deg. Then `memory-track` latched and the target was lost. The log does not say what the cluster was. `synced: target` in `state.jsonl` is matched by image column only and is not proof of identity here.

**Not caused by round 14.** `side_step` s3 in the same attempt had no far box: `memory-track` latched on a box at 24.6 deg, 0.73 m. The remaining baseline failures are all `blind_corner`.

**Turning away from the target (`round14/wrongway.py`, new metric).** Local: 11/575 runs, 4.9 s, the same on rounds 13 and 14. CI: round 12 3 and 2 of 115 runs, round 13 2, round 14 6, 7 and 0. The CI attempts vary too much to compare on one attempt each.

**Older defect found.** The give-way path republishes `last_target` with no age limit. A box in the corridor long after the loss makes the robot turn towards a column up to 15.9 s old. Round 13: 6 local runs, round 14: 9 (the latch had hidden 3), all `blind_corner`; up to 57 deg on the spot, and 0.42 m driven in one run.

**Correction to the E6 latch counts above.** The 354 of 798 latches with `box_range=inf` are not all boxes without a LiDAR return. The node also stores `inf` for a box beyond the predicted range + 1.5 m, so the two kinds are mixed. Finite memory-track ranges are capped by that rule, so only the 18 `edge` latches (0.87-2.52 m) say anything about far boxes.

**Next:** finish the five E6 cases; find what the LiDAR followed in `side_step` s2 and require the track to agree in range before a far box may wait; limit the age of the give-way target; then an independent audit of rounds 12-14. Motion: BLOCKED.

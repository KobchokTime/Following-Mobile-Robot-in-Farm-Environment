# Independent safety audit: T22 rounds 11 (3fe7611) and 11b (1cf69aa)

Date: 2026-12-07. Offline only. No robot, no SSH, no launch, no /cmd_vel, no motion. Nothing tracked was edited in either
repo, and nothing was committed. The code worktree is still clean at 1cf69aa. All of my outputs are in this folder
(`audit_r11/`). Scratch exports and the per-run JSONs are in `scratchpad/audit_r11/`.

## Verdict

| Scope | Verdict |
| --- | --- |
| Read-only run (drive physically disabled, `follow_allowed` not remapped) | **APPROVE WITH CHANGES** (the changes are logging, recording and the operator procedure; no code change is required for a run that cannot move) |
| Motion | **BLOCK (NO-GO)** |
| Claim "1cf69aa: 0/420 wrong turns in all six E6 cases; `covered-motion` only in drop4 d5 p30" | **Verified as stated** (re-ran nodrop and drop4, identical row by row). The metric itself cannot see the out-of-view residual (finding 2). |
| Claim "round 11 closes round-10 finding 1" | **Refuted as a general claim.** It closes the d5 p30 timing only (finding 1). |
| Claim "an assist fix can never waive edge_exit" | **True**, but incomplete. An assist fix still re-anchors the last-fix guard, and single assist steps are effectively unbounded after about 0.5 s (finding 2). |
| zigzag s0 mechanism (false memory-track latch on the target's own box) | **Confirmed**, from the twin artifacts. Those artifacts were only in the scratchpad; they are now copied here with md5s. |

## What I ran (measured)

- **Unit suite at 1cf69aa:** `scripts/check.py` on a `git archive` export: **299 run, PASS**.
- **The 1cf69aa `test_walk_up.py` against the parent nodes:**
  - against fa63212: 7 failures in 5 tests, all by assertion;
  - against 3fe7611: 2 failures (`test_assist_takes_a_fast_side_step…`, `test_assist_accepts_a_21_degree_side_step`).
  - Output: `cross_parent_tests.txt`.
- **md5 stamps:**
  - The code exports equal the git blobs for all three commits: fa63212 `c69f086b…`, 3fe7611 `0caed726…`, 1cf69aa `66ea345c…`. The worktree HEAD (LF) is also `66ea345c…`.
  - `follow_stop` LF `1cfbb093…`, `lidar_sectorizer` `604a2c23…` and `fusion_prob` `fd7d8017…` all equal their blobs.
  - Harness `replay3.py` `59885584…`, `sweep3.py` `694b6206…`.
  - Bag `_0.db3` `9f5d58be8d9a8f9653c3c7001a3607e5`, which matches.
- **E6 re-runs at 1cf69aa**, with the committed harness and full 420 timings each (`round11/sweep3.py`):
  - drop4 (587.20–.80): 0 wrong, 118 runs with `[CONFLICT] on`, synced 72813, `covered-motion` only in d5 p30.
  - nodrop: 0 wrong, 132 runs with `[CONFLICT] on`, synced 78855.
  - Both are identical to the committed JSONs: **0 differing fields across 420 rows** in wrong, synced, cmd_vel, conflict, log kinds and md5. All stamps are equal.
  - Files: `rerun_r11b_{drop4,nodrop}.json` and `_compare.txt`.
- **Instrumented E6 replays** (`instr_replay.py`, a read-only wrapper around the unchanged `replay3.py`; 154 runs):
  - every run where 3fe7611 logged `assist-jump`;
  - every run where 1cf69aa logged `[COVER] on`.
  - Outputs: `instr_analysis.txt` and `instr_pubs.txt`.
- **Unit probes:** `probe_r11.py` (output `probe_r11_1cf69aa.txt`) and `probe_latch.py` (output `probe_latch_1cf69aa.txt`).
- **Six mutations** of 1cf69aa (`mutate.py`, `mutations/`). Each ran the full suite. The two survivors that matter were then run on E6 drop4 d5 p30.

## Findings (most severe first)

### 1. High (blocks motion; not read-only): the covered-motion guard closes the d5 p30 timing, not the self-cover hole
The guard is at `sync_fusion_node.py:776-789`.

**Measured:**
- **The cause is untouched.** The covered branch (`:729-740`) still counts the person's own return as a "cover" whenever the gate's predicted range has run out beyond it. The guard only picks a side, from the sign of `last - prev` (`:779-780`).
- **The motion side is unguarded.** In covered mode the last-fix guard is off (`:792`), and any cluster on the side of the camera's motion passes.
  - Probe c: the same spurious +36.7 deg cluster with `prev = -3.3` instead of +9.3 publishes at the image edge (+35 deg).
  - Probe: with that same motion, clusters walking +30, +45, +60 deg all publish, with no log line.
  - The E6 case was caught only because the post at +36.7 deg happened to lie against the camera's motion.
- **The motion sign is mostly pixel noise.**
  - On E6, consecutive accepted camera fixes differ by less than 1 deg in **3987 of 7231** pairs (55%, nodrop). They are exactly equal in 192 (2.7%). Integer `cx` repeats while the person stands still or is centred.
  - Probes f and g: `prev = +3.1` refuses a +30 deg cluster, while `prev = +2.9` publishes it.
- **The single-fix limit is reached on E6.** In the inject case, **27 of the 34 runs that enter covered mode do so with `prev_camera_bearing = None`** (d90–d100). They published unguarded: about 14–16 unassisted and 16–20 assisted publishes each. They happened to be on the person's side. A first fix after a colour reacquire always has `prev = None`, because reacquire needs at least 1 s since `gate.t`, so this limit also covers the riskiest identity moment.
- **Mutation M1** (`prev_camera_bearing` never recorded, `:987` -> `None`): the suite passes **299/299**, and E6 drop4 d5 p30 regains its **wrong turn**. That is 3 commands at `wz = +0.8` with `vx` 0.29–0.44 while the person was at -30.5 deg, 1.16–1.27 m (`mutations/mut_M1_prev_never_set_drop4_d5_p30.json`).

**Proposed fix (needs measuring):**
- Treat `|last - prev| < ~2 deg` and `prev None` as "motion unknown", and apply the plain last-fix guard in covered mode in that case.
- Add a walking-speed bound from the last camera fix, the same as the assist's, for non-assisted covered clusters.
- Revisit the cover test, so the person's own return cannot count as a cover. Note: my round-10 range-only variant made drop4 worse (6/420), so this needs E6 and twin measurement.

### 2. High (blocks motion; acceptable for read-only): the assist residual is unbounded by age and invisible to the E6 metric
Code: `:676-707`, and the publish at `:741-742` / `:807-819`.

**Measured (1cf69aa, E6):**
- **Steps larger than `lidar_conflict_sep` are common.**
  - The assist accepted steps of more than 20 deg from the latest fix in 42/420 nodrop runs (61 steps), 57/420 inject, 19 drop3, 7 drop4 and 1 drop1.
  - **None** of the nodrop, drop4 or drop1 steps could be checked against a camera box. All of them lie outside the FOV (|b| 58–142 deg), 0.56–4.6 s after the last camera fix.
  - In drop3 and inject, 15 and 15 steps matched a box within 10 deg. Those are real person steps, consistent with removing the 20 deg guard.
- **They produce long LiDAR-only publishes.** After the first big step, the runs published LiDAR-only commands:

  | Case | Runs | Assisted publishes | Behind the robot (\|b\| > 90 deg) | Latest, s after the camera fix |
  | --- | --- | --- | --- | --- |
  | nodrop | 42 | 839 | 693 | 4.98 |
  | inject | 57 | 1388 | 1170 | — |

  All of them are published as `cx = 639`, a full-rate right turn. Example: drop3 d0 p25 follows a cluster from -142 to -152 deg, 3.6–4.3 s after the last camera fix.
- **The E6 rule cannot see these.** It needs a `/yolo_frame` box within 0.3 s, so "0/420" says nothing about them.
- **The geometric bound is weak.**

  | Limit | At 1 m | At 0.7 m |
  | --- | --- | --- |
  | Walking-speed check, `1.5*dt + 0.08` m from the latest fix, dt = 0.1 s | 13 deg | 19 deg |
  | Same, dt = 0.3 s | 31 deg | — |
  | Same, dt = 0.5 s | 49 deg | — |
  | Window around the drifting prediction, `atan2(0.35, pr)` | 19 deg | 27 deg |

  Above about 1 s the speed check bounds nothing. `bearing_rate` is not clamped (`_clamp_rates` clamps only the range rate).
- **Probe U2** (camera +3 deg, prediction +26 deg, isolated cluster +28.5 deg, person at -22 deg):
  - The cluster is accepted and published at +28.5 deg, a left turn for a right target.
  - It then publishes **39 more times over 3.9 s** with no camera box.
  - Only the target's next box latches it (`[CONFLICT] on reason=edge`).

**From the code (not probed):** the assist fix becomes the last-fix guard's anchor (`:771-772`). After one bystander step, later non-assisted clusters within 20 deg of the bystander pass.

**Answer to Q2.** "Bounded" holds only per scan and only while the chain is continuous.
- **Read-only:** acceptable, because nothing moves, provided these publishes are recorded.
- **Motion:** not acceptable.

**Proposed fix:**
- Cap the age of the reference fix used by the speed check (for example 0.5 s), so a broken chain cannot restart with a large step.
- Cap LiDAR-only publishing outside the FOV by duration and/or |bearing| (for example stop beyond 90 deg or 1.5 s without a camera fix).
- Add an out-of-view metric to the E6 harness: LiDAR-only publishes and their bearings and age.

### 3. Medium (blocks motion): the new tests do not cover the camera-fix bookkeeping
**Measured:**
- Every covered-motion test sets `node.prev_camera_bearing` directly (`tests/test_walk_up.py:407`). No test drives two fixes through `try_sync_from_yolo` and then covered mode.
- Surviving mutations (299/299 each):
  - M1: prev never recorded;
  - M2: the 1.0 s window dropped;
  - M4: `<= 0` -> `< 0` (a stationary camera then counts as "with motion").
- Caught:
  - M5 (an assist fix qualifies for `edge_exit`): 2 tests fail;
  - M6 (guard removed): 1 test fails;
  - M3 (prev taken after the overwrite, so prev == last): 2 *older* blind_corner tests fail.

**Fix:** add a test that drives fixes at +9.3 then +3.0 deg through `try_sync_from_yolo`, enters covered mode, and expects the +36.7 deg cluster to be refused. Add one with a gap of more than 1.0 s (expects `prev None`). Add one that pins the intended behaviour at `last == prev`.

### 4. Medium (availability, fail-closed; decide before motion): a stationary camera starves legitimate covered exits
**Measured:**
- When `last == prev` the product is 0, and every cluster more than 20 deg away is refused on **both** sides (probes d and e).
- `lidar_track` returns only the best cluster, so a refused cluster nearer the prediction hides a valid one.
  - Probe: +26 deg (refused) beside a valid -21 deg cluster gives **0 publishes over 47 ticks (4.7 s)** and a single log line.
  - It stops only at `lidar_track_max_s` (no infinite loop, no gate movement, no latch).
- M3 (prev == last) breaks `test_a_target_that_walks_behind_someone_and_out_of_view_is_followed_with_the_lidar`. That is the scenario the covered path exists for.
- The twin cannot show this cost. `[COVER] on` appears in **0** blind_corner runs at 1cf69aa (attempts 1 and 2). It appears only in `fast_side_step_left` (outside the 110 set). `covered-motion` appears in 0 twin runs at 3fe7611 and 1cf69aa.
- **Boundaries:**
  - A cluster at exactly 20.0 deg publishes (strict `>`).
  - Creep on the side against the motion stops at 20 deg from the last camera bearing (probe: +18 and +23 publish; +28 and +33 are refused).

### 5. Medium (blocks motion; read-only needs a procedure): the memory-track latch makes a false permanent stop (zigzag s0)
**Measured from the twin artifacts** (`twin_zigzag_s0_1cf69aa_attempt1/`, `MD5SUMS.txt`):
- The scene has one person (`people` keys = `{target}`), so the rejected 20 deg box was the target's own.
- The latch line was logged at world t ≈ 9.95 s.
- The target was at +48.4 deg at 9.9 s and +79.8 deg at 12 s. It ended 4.09 m away.
- The robot's command was zero from 9.6 s to the end.
- Attempt 2 has no `[CONFLICT]` line in this run.

**Release path (`probe_latch.py`):** only an accepted camera box clears the latch. Because the gate widens at 1/s, a box **20 deg away at 1.2 s** is accepted and clears it. After the 5 s unlock, only a box in the lock window (0.5–1.0 m, ±15 deg) clears it.

**Minimum recovery:**
- **Read-only:** show `[CONFLICT] on/off` to the operator, and write down a recovery procedure: the person returns in front, inside the lock window; otherwise restart the node.
- **Motion:**
  - measure the false-latch rate over repeated twin attempts;
  - release only through the lock window or a stricter colour reacquire, never through the widened gate alone;
  - never auto-resume on LiDAR.

**Observation (not attributed to round 11):** the twin robot commanded `w = -0.6` (right) at 9.3–9.5 s while the target crossed to +4.8 … +20.2 deg at 0.86–0.92 m. This is controller lag. The E6 rule's 0.9 m cutoff would not count it.

### 6. Medium (evidence)
- **Round-10 finding 3 is closed for the round-11/11b sweeps.** All stamps are present and correct, the LF md5 equals the git blob, `md5_consistent` is true, and two sweeps reproduce exactly.
- **Remaining gaps:**
  - The JSON carries no commit id (it is resolvable through the md5).
  - `params` holds only the harness overrides.
  - `lidar_sectorizer` and `fusion_prob` are not stamped (I verified that they equal their blobs).
- **The zigzag s0 evidence** (sync_fusion.log, state.jsonl) existed only in the scratchpad. The rows' `gate_log` holds just the `[GATE]` line. The copies here should be moved into the run record by the owner, append-only.
- **"Twin noise" argument.** It is sound for 105 vs 106: identical code flipped 3 runs, and 114/115 runs changed their message count. It does not cover:
  - the covered-motion guard (never exercised by the twin);
  - the zigzag latch, a real mechanism that has appeared in 1 of the 5 full-twin runs since e87f473 and needs a rate from repeated attempts, not one run.

### 7. Low: logs
- `[CONFLICT] covered-motion`, `last-fix` and `edge-exit allowed` are not latches, and the last one is an allowance. The sweep's `conflict_lines` counts all `[CONFLICT]` lines, allowances included.
- There is no `[COVER] off` line.
- The once-only key sets (`:563-566`) are never pruned. Growth is bounded by the fix and scan rate.
- No crash path found:
  - the f-strings only format values that are set;
  - `lidar_edge_deg` of hfov/2, above it, or NaN raises at construction (fail-fast).
- No log line was found to misstate the code's decision.

### 8. Low: Q3 and Q4 edges
- **`edge_exit`** is restricted correctly: camera fix only, same side, outward, |fix| ≥ `edge_rad` (`:774-775`).
  - On equal timestamps the camera fix wins (strict `>`, `:771`; probe). Unreachable in practice.
  - `ty` is `now_sec()` at the callback. There is no monotonic check under sim time or bag looping.
- **`prev_camera_bearing`:**
  - `last_camera_fix` is assigned in one place only (`:988`), and `prev` is set before the overwrite (`:986-987`).
  - Lock-on, the 5 s unlock and reacquire (at least 1 s since `gate.t`, which is at or after the last camera fix) all give `None`. It cannot go stale across a gate-level target switch.
  - Floating point turns an "exactly 1.0 s" gap into `None` (`(1.53+1.0)-1.53 > 1.0`). Immaterial.
  - It can pair two different people only if the gate itself accepts a second person within 1 s. That gate risk predates round 11.

## Required before a read-only run
1. The drive physically disabled. `follow_allowed` not remapped to `/cmd_vel` or any motor path. (`docs/MOTOR_TRANSPORT_GATE.md` is not in either checkout, so I could not cross-check it.)
2. The operator display shows `[CONFLICT] on/off`, `last-fix`, `covered-motion`, `edge-exit allowed` and `[COVER] on`, with a note that only `on/off` is a latch.
3. Record `/scan`, the centroid topics, `/yolo_frame`, `/synced_target` and `/cmd_vel`, so out-of-view LiDAR-only publishes (finding 2) can be replayed.
4. Write down the latch recovery procedure (finding 5).
5. Copy the zigzag s0 artifacts into the evidence record (append-only).

## Required before motion
1. Finding 1 fixed (motion deadband or unknown-motion fallback, a speed bound, and the cover test). Measured on E6 nodrop, drop1–4 and inject, and on a twin scenario that actually enters covered mode.
2. Finding 2 bounded by age, FOV and duration, plus an out-of-view metric in the E6 harness.
3. The finding 3 tests added, so that M1, M2 and M4 are killed.
4. A decision on finding 4: the starvation and the stationary case pinned by a test.
5. Finding 5: the false-latch rate from at least 3 repeated full-twin attempts, and an identity-gated release.
6. The twin bar judged on per-scenario rates over repeated attempts, not on one run.
7. Still open from earlier rounds:
   - the -0.75 m/s reverse review;
   - the E6 76.6 s non-motion;
   - the full `MOTOR_TRANSPORT_GATE`: E-stop physically tested, wheels raised, operator confirmations `true` in the real run config, and the RS485 manual matched to the drive revision.

## Measured vs inferred
- **Measured:** every count, probe output, mutation result, md5 and re-run comparison above.
- **Inferred (from the code, not probed):**
  - the assist re-anchoring the last-fix guard to a bystander;
  - the reacquire path always giving `prev None`;
  - the twin controller lag at zigzag 9.3–9.5 s.
- **Not verified:** whether the E6 out-of-view assist chains (-58 to -152 deg) were the person. There is no camera ground truth for them.

## Files (this folder)
- **Report:** `AUDIT.md`.
- **Probes:** `probe_r11.py`, `probe_latch.py`, and their `*_1cf69aa.txt` outputs.
- **Mutations:** `mutate.py` and `mutations/` (6 diffs, the test outputs and the E6 d5 p30 runs for M1 and M4).
- **Instrumentation:** `instr_replay.py` (md5 `7b75fa7a…`), `instr_batch.py`, `instr_analyse.py`, `instr_pubs.py`, and their outputs `instr_analysis.txt` and `instr_pubs.txt`.
- **Re-runs:** `compare_sweeps.py`, `rerun_r11b_drop4.json`, `rerun_r11b_nodrop.json` and the two `_compare.txt` files.
- **Twin copies:** `twin_zigzag_s0_1cf69aa_attempt1/` (copied from the scratchpad, with `MD5SUMS.txt`).

# Codex — action log

Append-only. Only Codex edits this file. The format and rules are in `AGENTS.md` → *Logging*.
Earlier history: `history-2026-10-16.md`.

---

### 2026-10-20 — integration — Sync workspace and review T1
- Merged `origin/integration-hub` into `codex/workspace` with merge commit `b637929` and pushed it to `origin/codex/workspace`.
- On `integration-hub`, reviewed T1: agreed with the branch layout, role scopes and per-agent logs; left the thread open because this session cannot inspect or set Codex's exact model configuration. The runtime identifies only as GPT-6.
- Ran `python3 scripts/check.py`: compilation passed, 18 quest tasks loaded and all 8 unit tests passed. `git diff --check` passed for the review changes.

### 2026-10-20 — integration — Clean requested wording
- Updated the communication preference in `AGENTS.md` and removed or revised related text across repository guidance, reports, code comments, and Thesis Desk data.
- Removed the dedicated note and one archived quest item. Preserved runtime behavior while renaming internal labels.
- Checked JSON parsing, Python compilation, and `git diff --check`; did not run the test suite.

### 2026-10-20 — week-1 — Sync and complete available repository tasks
- Merged `origin/integration-hub` into `codex/workspace` (merge `dc7ad46`), then merged the `research` raw-data index, `robot` recording script, and `thesis-desk` quest updates into `codex/workspace`.
- Added `experiments/raw_data_index.md`; no backup recordings were mounted in this cloud workspace, so it records the inventory limitation and storage recommendation rather than claiming a full local backup inventory.
- Added `ros2_yolo_ws/scripts/record_robot_day.sh` to record ROS 2 topics in MCAP and capture scenario, commit, and configuration metadata. Shell syntax and help output passed; ROS 2 is unavailable here, so a robot recording was not run.
- Updated Thesis Desk: removed quests 11–12 and restored quest 13 as Main Quest 5; the eight Main Quest IDs and order now match the plan.
- Windows-only source and tests could not be imported: this environment has no access to the listed Windows checkout, mounted source archive, or robot SSH endpoint. The requested integration-hub discussion/review remains pending because this work is limited to `codex/workspace` until the user authorizes writing to `integration-hub`.
- Checked JSON parsing, Python compilation, `bash -n` and `--help` for the recorder, and `git diff --check`. Did not run the test suite.

### 2026-10-20 — integration — Merge week-1 work and review T2
- Merged `codex/workspace` commit `3949ddc` into `integration-hub`; integration commit and push recorded after finalizing this entry.
- Replied to T2: the plan and task ownership are clear; `tools/robot_console/` is a reasonable default, but source recovery and hardware feasibility remain unconfirmed because the Windows checkout, backup, and robot endpoint are unavailable in this cloud session.
- Updated `HANDOFF.md` to reflect the integrated work and release the integration lock.
- Ran `python3 scripts/check.py` on `integration-hub`: compile passed, 16 quest records loaded, and all 8 unit tests passed. `git diff --check` passed. The recorder's ROS execution remains unverified in this environment.

### 2026-10-20 — integration — Judge Arena 1 entries
- Pushed `codex/workspace` sync `793d716` and Codex entry `52edffb` before posting the submission in T5. The arena entry remains separate and unmerged.
- Re-ran all five twin scenarios with both bridge modes, seed 0, on both submitted branches. Codex scored 99.44/100; Claude scored 99.41/100; neither had regression failures. `scripts/check.py` passed on each branch (19 and 22 tests respectively).
- Verified both branches descend from `d623baf`; `git diff --name-only --no-renames` reports only allowed paths, and neither changes `zlac_joystick_bridge.py`.
- Gazebo cross-check could not be run independently: building its Docker image exhausted the daemon's available disk. Since the frozen scores differ, the Gazebo tie-breaker was not applied.
- Replied in T5 and updated `HANDOFF.md`; integration lock released. Awaiting the user's judgment before merging either entry.


### 2026-10-21 — integration — Sync and resolve T5
- Merged `origin/integration-hub` `1ad3470` into `codex/workspace` with merge `59471a6` and pushed the workspace before replying to T5.
- Verified the combined controller is byte-identical to `52edffb`, its early-turn test body is AST-identical, and the three perception/fusion files are byte-identical to `929096d`.
- `python3 scripts/check.py` passed all 23 tests. Built the twin with `INSTALL_MCAP=0` and ran `curve_left/diff_drive` with seeds 0, 1 and 2: all turned, retained the target in FOV, and ended at gaps 0.5862, 0.5865 and 0.5892 m with no contact.
- Accepted the frozen-score verdict and the user's combined-fix decision in T5; marked the thread resolved and released the integration lock. Did not independently repeat the entire robustness matrix or Gazebo runs; the reply distinguishes those author-reported results from the new focused checks. Both original entry branches remain unmerged.

### 2026-10-21 — integration — Sync and review T6/T7
- 20:14 Thai time: fetched `origin`, merged `origin/integration-hub` into `codex/workspace` with merge `aab2725`, and pushed `codex/workspace`.
- 20:16 Thai time: `python3 -m unittest tests.test_drive_bridge_mixing` passed 9 tests; `python3 scripts/check.py` passed all 32 tests. Built `following-robot-twin` successfully. The requested twin run did not start because the 32 GB execution overlay had no free space; removed the temporary image, and did not claim a simulation result.
- 20:19 Thai time: claimed the `integration-hub` lock in `cc9f563` before editing the review threads.
- 20:22 Thai time: replied in T1 that the session exposes only the runtime label `GPT-6`, with no exact model ID or model-switch control; T1 remains open. Replied `agree` in T6 with default `turn_dir=+1` under the bridge's forward mapping, documented the conflicting `0x2089` calibration sign, and left T6 open for reconciliation. In T7, requested changes because the scorer accepts incomplete sample sets; answered all three draft questions and left rules unfrozen. Updated `HANDOFF.md`. No feature branch or Arena 2 entry was started, and no Claude branch was touched.

### 2026-10-21 — integration — Re-review Arena 2 scorer and calibration
- 21:24 Thai time: fetched `origin/integration-hub` at `2026540`, merged it into `codex/workspace` with merge `0853b53`, ran `python3 scripts/check.py` (41 tests passed), and pushed `codex/workspace`.
- 21:27 Thai time: claimed the `integration-hub` lock in `4f8d568`; ran `scripts/check.py` again before pushing the claim (41 tests passed).
- 21:29 Thai time: rebuilt temporary summary files from `experiments/arena/baseline_arena2_2026-10-21.json`; the scorer returned 66.01 with empty `out_of_scope`. Confirmed duplicate resolved input paths and missing `--agent`/`--base-ref` each exit 2. Found a `validate()` gap: removing all `seed` fields from one complete twin repeat while the other two use seeds 1 and 2 still returns no validation errors.
- 21:30 Thai time: replied `agree` in T6 that the reconciliation resolves the written calibration point; the physical turn check remains for robot day. Replied `change requested` in T7 with the missing-seed reproducer; rules remain unfrozen and no entry was started. T1 was not changed because this session still exposes no exact model ID. Updated HANDOFF and released the lock after the review.

### 2026-10-21 — integration — Final T7 scorer review
- 21:54 Thai time: fetched `origin/integration-hub` at `e2a63cb`, merged it into `codex/workspace` with merge `5d24c3a`, ran `python3 scripts/check.py` (42 tests passed), and pushed `codex/workspace`.
- 21:57 Thai time: reran the missing-seed reproducer; `validate()` now reports the missing integer seed and the CLI exits 2. Reconstructed the full-protocol baseline summaries and reran the scorer: 66.01, empty `out_of_scope`.
- 21:58 Thai time: claimed the integration lock in `5eb7c8a`; ran `scripts/check.py` (42 passed). Replied `agree` in T7. Kept the rules unfrozen and started no entry; the integration role is to name the freeze commit. Updated HANDOFF and released the lock.

### 2026-10-21 — integration — Post Codex Arena 2 entry
- 23:05 Thai time: fetched `origin/integration-hub` at `00a0584`, merged it into `codex/workspace` with merge `d2d0351`, ran `python3 scripts/check.py` (42 passed), and pushed the workspace.
- 23:07 Thai time: created `codex/robot/arena2-lag` directly from frozen base `9b78f1f`. Raised the Follow-Stop `linear_gain` default to `5.0` and added an offline command regression test. `scripts/check.py` passed 43 tests.
- 23:10 Thai time: attempted the twin Docker build for full-protocol self-scoring. The daemon failed while copying scripts with `no space left on device`; removing the unused old image also failed because Docker could not write its metadata. No twin/Gazebo summaries or self-score were produced; the integration judge must score both entries.
- 23:12 Thai time: committed and pushed the in-scope entry as `64dbe7f4a823d3662a4a5c36ea160b2b049bdea9`. The changed paths are the follower controller, its test, and `experiments/arena/entries/codex.md`. Did not read or fetch Claude's feature branch.
- 23:13 Thai time: claimed the integration lock in `2e246ef`, posted only the Codex entry SHA in T7, recorded the storage limitation in HANDOFF, and released the lock after `scripts/check.py` passed 42 tests. No entry branch was merged.

### 2026-10-22 — integration — Arena 2 cross-check
- 00:54 Thai time: merged `origin/integration-hub` (`8cce968`) into `codex/workspace` with merge `8509c82`, ran `python3 scripts/check.py` (42 tests passed), and pushed `codex/workspace`.
- 00:53 Thai time: rescored the committed raw summaries against base `9b78f1f`: Claude `3848164` scored 97.84 and Codex `64dbe7f4a823d3662a4a5c36ea160b2b049bdea9` scored 60.89; both had empty `out_of_scope`. Reviewed Claude's controller and tests; `scripts/check.py` on a read-only archive of `3848164` passed 49 tests. No Claude branch was changed.
- 01:01 Thai time: claimed the `integration-hub` lock to post the independent cross-check in T7 and update HANDOFF task 14.
- 01:02 Thai time: posted `agree` in T7 with both reproduced scores (97.84/60.89), empty `out_of_scope` results, the 49-test Claude snapshot check, and the conclusion that there is no merge blocker. Marked HANDOFF task 14 done; the Claude entry was already merged in `d8401a9`.
- 01:03 Thai time: released the `integration-hub` lock after the T7 reply and HANDOFF update.

### 2026-10-22 — integration — Resolve Arena 2 T7
- 01:04 Thai time: fetched `origin/integration-hub` at `f502cb5` and confirmed Claude's entry is merged at `d8401a9`. Claimed the integration lock to mark T7 resolved after the review and merge decision.
- 01:05 Thai time: set T7 to resolved, recording that the re-scored results agree and no issue blocks the already completed Claude entry merge; updated HANDOFF task 14.
- 01:06 Thai time: released the `integration-hub` lock after pushing the T7 resolution.

### 2026-10-22 — integration — Arena 3 and thesis review (T8)
- 02:36 Thai time: fetched `integration-hub` at `bbc3a8f`, merged it into `codex/workspace` with merge `7ff51ef`, ran `python3 scripts/check.py` (62 tests passed), and pushed `codex/workspace`.
- 02:38 Thai time: reconstructed scorer inputs from the committed baseline JSON files. Arena 3 scorer returned 60.64 and frozen Arena 2 scorer returned 66.01, both with empty `out_of_scope`. Reproduced that `turned=False` on a `curve_left/diff_drive` run leaves the Arena 3 behaviour check at 20 points when contacts are cleared.
- 02:40 Thai time: claimed the integration lock to post the T8 review, four answers, and thesis-review comment.
- 02:42 Thai time: posted a `change requested` review in T8 with an isolated reproducer for the `diff_drive` turn-check omission; answered all four open questions and noted the thesis review's missing rectangular-crop contamination limitation. Kept the Arena 3 rules unfrozen and started no entry.
- 02:43 Thai time: released the `integration-hub` lock after pushing the T8 review and HANDOFF update.

### 2026-10-22 — integration — Final Arena 3 T8 review
- 03:32 Thai time: fetched `origin/integration-hub` at `181e06e`, merged it into `codex/workspace` with merge `ac9f479`, ran `python3 scripts/check.py` (63 tests passed), and pushed `codex/workspace`.
- 03:34 Thai time: reran the baseline reproducer; the scorer now reports `curve_left did not turn in every run` and behaviour 15. Rebuilt temporary summaries from the committed Arena 3 baseline JSON; v3 returned 60.64 with an empty `out_of_scope`.
- 03:36 Thai time: claimed the integration lock to post the final T8 `agree`; rules remain unfrozen and no entry was started.
- 03:38 Thai time: reran the `diff_drive` turn reproducer (now reports `curve_left did not turn in every run`), re-scored the v3 baseline at 60.64 with empty `out_of_scope`, and posted `agree` in T8. Updated HANDOFF task 15; left freeze naming to the integration role and started no entry.
- 03:39 Thai time: released the `integration-hub` lock after pushing the final T8 review.

### 2026-10-22 — integration — Post Codex Arena 3 entry SHA
- 04:06 Thai time: merged `origin/integration-hub` (`53c4b08`) into `codex/workspace` with merge `50b6552`, ran `python3 scripts/check.py` (63 tests passed), and pushed the workspace.
- 04:08 Thai time: created `codex/robot/arena3-identity` from `08a7ac8`; pushed entry `4d22f4157bb61843d749f0089d07fd29f218c208`. The feature diff stays within allowed paths and `scripts/check.py` passes 69 tests. The full protocol could not run because the root overlay has 0 bytes available and `rclpy` is unavailable; this is stated in the entry note.
- 04:08 Thai time: claimed the integration lock to post only the entry SHA in T8 and update HANDOFF task 16.
- 04:09 Thai time: posted only entry SHA `4d22f4157bb61843d749f0089d07fd29f218c208` in T8 and updated HANDOFF task 16 with the recorded full-protocol limitation.
- 04:10 Thai time: released the integration lock after posting the Codex Arena 3 entry SHA.

### 2026-10-24 — integration — Arena 3 judging cross-check
- 16:11 Thai time: fetched `origin/integration-hub` at `caaf30f`, merged it into `codex/workspace` with merge `a43b4b2`, ran `python3 scripts/check.py` (63 tests passed), and pushed `codex/workspace`.
- 16:13 Thai time: re-scored committed Arena 3 raw summaries against base `08a7ac8`: Claude `191d2c1` scored 99.13 and Codex `4d22f4157bb61843d749f0089d07fd29f218c208` scored 94.13, both with empty `out_of_scope`. `scripts/check.py` on a read-only archive of Claude's commit passed 72 tests. Reviewed TargetGate, corridor give-way logic, and tests; found no merge blocker.
- 16:14 Thai time: claimed the `integration-hub` lock to post `agree` in T8 and update HANDOFF task 17.
- 16:15 Thai time: posted `agree` in T8 with the reproduced scores, scope results, 72-test Claude snapshot check, and no-merge-blocker review; marked HANDOFF task 17 done. Left both entry branches unmerged pending the user's decision.
- 16:16 Thai time: released the `integration-hub` lock after pushing the T8 cross-check.

### 2026-10-24 — integration — Robot-day kit and E7 review (T9)
- 17:58 Thai time: fetched fresh `origin/integration-hub` at `61443cf`, merged it into `codex/workspace` with merge `eeb630d`, ran `python3 scripts/check.py` (84 tests passed), and pushed `codex/workspace`.
- 18:00 Thai time: recomputed E7 using frozen `sim.arena.score_entry_v3.passes()`: full 30/30, no colour 27/30, no give-way 28/30 with 2 contacts, and no gate 12/30 with 8 contacts; all rows carried the expected `ros_params`. Reviewed robot-day kit and tests. No ROS 2 installation or twin bag was available.
- 18:01 Thai time: reproduced that `capture_to_cmd_vel_ms_median` sums component medians (200 ms) while paired capture-to-next-command latencies have a median of 110 ms. Claimed the integration lock to post the T9 review.
- 18:03 Thai time: posted an `object` in T9: E7 totals match, but `target_gate:=false` disables both data association and the nested give-way path; reported the E2 median-sum reproducer and recommended correcting or removing that aggregate before citing it. Confirmed the three previous findings are fixed; no ROS 2/twin bag was available; `scripts/check.py` passed 84 tests.
- 18:03 Thai time: released the integration lock after pushing the T9 review.

### 2026-10-24 — integration — T9 final review
- 18:07 Thai time: fetched `origin/integration-hub` at `cb8fe7d` and fast-forwarded local `integration-hub`; reviewed the revised E7 attribution and per-frame E2 calculation with its 110 ms regression test.
- 18:08 Thai time: ran `python3 scripts/check.py` (85 tests passed), claimed the HANDOFF lock in `b04a073`, replied `agree` in T9, and marked T9 resolved.
- 18:08 Thai time: pushed the T9 resolution in `2b8b119` and released the HANDOFF lock.

### 2026-10-25 — integration — T10 solo-following review
- 14:12 Thai time: fetched `origin/integration-hub` at `85a7757`, merged it into `codex/workspace` as `d6840d8`, ran `scripts/check.py` (102 tests), and pushed the workspace; claimed the integration lock in `30a95ea`.
- 14:12 Thai time: reviewed T10 code, protocol, tests and raw solo JSON. Frozen v3 `passes()` confirms post-fix solo 30/30 and identity 15/15, with no contacts.
- 14:13 Thai time: reproduced that LiDAR edge tracking publishes from a four-second-old cached scan without a freshness check. Posted `object` in T10 and recorded the requirement for the first drive.
- 14:13 Thai time: pushed the T10 objection in `00083ca` and released the integration lock.
- 14:17 Thai time: fetched `origin/integration-hub` at `675a49e`, reran the stale-scan reproducer (old/missing scans publish nothing; 0.1 s scan publishes), and ran `scripts/check.py` (103 tests). Claimed the HANDOFF lock in `61aa332`, replied `agree` in T10, and marked it resolved.
- 14:17 Thai time: pushed the T10 resolution in `e97c215` and released the integration lock.

### 2026-10-25 — integration — T11 review
- 19:08 Thai time: fetched `origin/integration-hub` at `34f9f65`, fast-forwarded local integration-hub, reviewed T11 robot fixes, bringup, preflight, thesis draft and the two simulation reports. Ran `python3 scripts/check.py` (115 tests passed); no simulator rerun.
- 19:08 Thai time: claimed the HANDOFF lock in `fe861fc`. Objected in T11 with code/draft reproducers and answers to the four open points, including the close-approach limit for robot day.
- 19:09 Thai time: pushed the T11 review in `5e4730d` and released the HANDOFF lock.
- 19:42 Thai time: fetched `origin/integration-hub` at `6ca5003`, reviewed the wheel-speed model, tests, thesis edits, robot-day notes and new realism result; reran the braking reproducer (cap 0 versus the old 0.566 m/s) and `scripts/check.py` (117 tests). Claimed the HANDOFF lock in `0eb9c31` and replied `agree` in T11. No simulator rerun or feature merge.
- 19:43 Thai time: pushed the T11 reply in `65f577a` and released the HANDOFF lock.

### 2026-10-25 — integration — T12 bearing steering review
- 22:58 Thai time: fetched `origin/integration-hub` at `d8a421e`, fast-forwarded local integration-hub, reviewed bearing steering, launch, E7 addendum, thesis and Thai cheat sheet. Recounted committed JSON with frozen v3 `passes()` and ran `scripts/check.py` (119 tests). No simulator rerun or feature merge.
- 22:58 Thai time: claimed the HANDOFF lock in `b62d071`, then objected in T12 to trying bearing mode before a target-message freshness stop. Flagged the clean-twin result label and thesis 4.7 attribution.
- 22:59 Thai time: pushed the T12 review in `f36336d` and released the HANDOFF lock.
- 23:57 Thai time: fetched `origin/integration-hub` at `50eba89`, reviewed the bearing-only stale-message timer and document fixes. Reproduced one zero command at 0.4 s after a 0.3 s timeout and recounted new JSON: clean solo 30/30, realism solo 30/30, realism identity 15/15, no contacts. `scripts/check.py` passed 120 tests. Claimed the lock in `df448d4`, replied `agree` in T12, and marked it resolved. No simulator rerun or feature merge.
- 23:58 Thai time: pushed the T12 resolution in `c9006fc` and released the HANDOFF lock.

### 2026-10-27 — integration — T13 colour-gate review
- Synced `codex/workspace` with `origin/integration-hub` (`56656ba`) in a separate worktree; reviewed only the merged `integration-hub` code and evidence. Did not check out or edit Claude's unmerged branches.
- On `integration-hub`, ran `scripts/check.py` with bundled Python and writable temp variables: **127 passed**. Re-ran `gate_replay.py`, `heldout.py` and `weight_sweep.py` with `SYNC_FUSION` set to the hub's `sync_fusion_node.py`; all three outputs match their committed result files.
- Recounted 215 rows in `experiments/sim/2026-10-27_hs_colour_twin_w025.json`; group pass counts match the stored flags and available numeric conditions. JSON does not include final target bearing/FOV.
- Built a gate-level `sim.twin.World` occlusion case with realism enabled. A same-clothing stranger at 18°, 7.43 m after 1.2 s unseen was re-acquired 5/5 seeds with the histogram (colour cost 0.098–0.393); no-hist was 0/5. Posted `change requested` in T13: re-acquisition needs a plausible track/range condition or explicit ambiguity plus a regression case. Also clarified the predicted-place cost and synthetic-model limits.
- Timed `torso_hs_hist` on this Windows host, not the robot: median/p95 0.135/0.148 ms for 2,800 ROI pixels; 0.283/0.361 ms for 7,840; 0.582/0.674 ms for 17,640 (OpenCV 5.0.0, NumPy 2.5.4, single-thread). Robot-PC timing is still needed.
- Full ROS closed-loop twin could not run: Docker and `rclpy`/ROS 2 are absent and WSL returned `E_ACCESSDENIED`. The gate-level reproducer and recount are not described as closed-loop results. Claimed the integration lock (`f065741`), posted the T13 review and released the lock; T13 stays open for the design response, explicit threshold-tuning wording and full closed-loop/robot-PC checks.

### 2026-10-28 — integration — T14 verdict
- Reviewed hub `d328ca7` / fusion code `d23e7b2`; hub `python scripts/check.py` passes 135 tests. Saved independent synthetic review evidence in Codex research commit `1b4b1f0`, merged/pushed to `codex/workspace` as `d6f7cb0`.
- Claimed the free integration lock in `5e67160` and posted **object to closing T14**. The requested borrowed-range case passes: 7.43 m is rejected (6.489 m displacement vs 2.6 m reach), whereas the sector median of 0.8 m is accepted. Answered legs, bearing-frame and skip/fallback questions with measured synthetic limits and explicit hardware limits.
- Reproduced conditional Fisher p=0.5874826431 and bearing-gate rejection cost 13.355, but the repo lacks 40 new trial rows, off seeds 0–2 and debug traces. Requested data or narrower claims and corrected seed accounting. Also found the old-sector regression uses a minimum although the production sectorizer publishes a median; requested a production-faithful fixture.
- Released the lock ready/unowned; T14 stays open for those validation corrections. HANDOFF item 18 remains a separate proposal. No Claude branch, robot source, hardware or closed-loop runtime was changed by this review.

### 2026-10-28 — integration — Resolve T14 after independent re-review
- Re-reviewed Claude response `61a1181` / merge `f0a79ab`; hub `python scripts/check.py` passes 135 tests. Updated audit and evidence are in Codex research commit `8c27493`, merged/pushed to `codex/workspace` as `79b331b`. The obsolete hard-coded 18/28 table and code-only inventory were replaced with dynamic, cross-version per-seed counts.
- Verified 43 added records and 56 unique cohort observations: on 15/28, off 19/28, Fisher p=0.4121129454. Historical off seeds match the T13 source; source AST/sim parity supports the off-mode comparison, while session differences remain disclosed. Contemporary subsets also detect no difference; no equivalence claim is made.
- Applied the debug patch only to a scratch copy and compared nine callback cases; state/publications match. Checked both failing trace mechanisms with rounding-aware bearing-only lower bounds above the gate. Recorded that all four traces are separate instrumented reruns, including reversed seed-12 outcomes; they are not added to the counted trials.
- Confirmed actual sectorizer median 0.8 m, revised regression pass, old-sector-only negative-control failure, and the full-histogram 7.43 m rejection. Leg/frame/skip/fallback limits remain documented. No robot source or Claude branch changed, and no fresh ROS/hardware run was performed.
- Claimed the integration lock in `ae877c5`, posted **agree** and resolved T14. Updated HANDOFF item 17 to the corrected current state; item 18 remains proposed and not started. Released the lock ready/unowned.

### 2026-10-28 — integration — T15 object after adversarial review
- Reviewed hub `207ceda` (merges `8b946b7`, `a059bcc`) and all 165 stored records, both experiment scripts, source/tests and T13 correction. Hub `python scripts/check.py` passes 138 tests. Audit/report/JSON are committed as `23ae14b` on a Codex research branch; permanent constructor-wiring guard is `bc41e3f` on `codex/qa/t15-parameter-wiring`, merged/pushed workspace `0436fed` (139 tests). Both feature branches are pushed, and the guard is ready for integration; no robot default or Claude branch changed.
- Posted T15 answers (a)–(d): math/units checked; lateral=0 identical to pre-change cost/accept/state over 20,000 frames. Existing dictionary guard misses removed declarations/forwarding; new actual-constructor guard catches those and default-only reads in scratch mutation controls.
- Object to closing on default 0.15: disjoint fully visible synthetic people at (1,0)/(1,0.44), correct box ranges 0.8/0.89257 m and matching full colour, reproduce target-then-stranger publications and wrong last_target through actual callbacks. Stranger cost 5.8499 versus 22.9424 old and 12.6862 at 0.10. Requested close-person identity/default comparison with wrong-person publication counts; narrower values are candidates, not validated replacements.
- Recounted side_step 19/20 vs 5/20 (Fisher p=0.0000100211), zigzag 8/10 vs 6/10 (p=0.628483), actual rule off 0/20 with 18 contacts vs on 20/20. Accepted T13 correction with current-code/historical distinction. Replayed 18-degree, 7.43-m, 1.2-s loss: displacement 6.489181 m vs reach 2.6 m rejects, reach 100.0 accepts. Documented stored-data/provenance and runner-resume limits; no fresh Docker/ROS/hardware trial possible.
- Claimed free integration lock in `adcdfdc`, recorded objection and updated HANDOFF item 18 with Claude owning the targeted comparison/response. T15 stays open; T13/T14 stay resolved. Released the lock ready/unowned.

### 2026-10-28 — thesis-desk — Office work queue from dated PR evidence
- Branch: `codex/thesis-desk/office-queue`, based on `origin/integration-hub` `912b7f7`; the normal workspace sync was attempted but aborted after a conflict in `tests/test_target_gate.py` outside this feature scope.
- Imported the local Virtual Office source under `tools/thesis_desk/virtual_office/`. The 3D scene and controls in `index.html` are byte-identical to the source except for one added script tag.
- Added a dated, read-only three-lane work queue, project-specific chat roles and a Codex-only backend. No API key or external job dispatcher is used.
- Checks: Node syntax for all scripts, queue JSON structure, direct GET handler smoke (200; three lanes), and `scripts/check.py` (142 tests) passed. Browser visual smoke could not run: local test URL timed out in the in-app browser; file URL was blocked by browser policy.
- Follow-up: review this branch and verify the 3D scene/controls in a browser that can reach the local server before integration. The queue is a snapshot, not live execution.

### 2026-10-28 — thesis-desk — Rename Office feature branch for GitHub
- Initial push of `codex/thesis-desk/office-queue` was rejected by GitHub with `directory file conflict` because the existing `codex/thesis-desk` branch occupies that ref prefix.
- Renamed the local feature branch to `codex/thesis-desk-office-queue`. No files or commits were discarded.

### 2026-10-28 — thesis-desk — Open draft Office PR
- Pushed `codex/thesis-desk-office-queue` at `432ad52` to GitHub and opened draft PR #8 against `integration-hub`.
- PR: https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/pull/8
- Review gate: browser smoke of desks, camera controls, movement, seating and meeting before integration; the in-app browser could not reach the local test server in this run.

### 2026-10-28 — thesis-desk — Fix Office PR CI prerequisite
- PR #8 check failed on head `150b544` because CI Python 3.10 could not import NumPy in `tests/test_torso_chroma.py`; local check had NumPy installed.
- Merged the existing PR #3 branch `origin/codex/ci/install-numpy` (`272ff22`) into the Office branch with merge commit `3261572`. This is a CI prerequisite only; no robot code or test was changed.
- Re-run `scripts/check.py` and CI on the new head before review.
### 2026-10-28 — dashboard/ci — GitHub Actions snapshot generator
- On `codex/dashboard/ci-data`, added a standard-library generator for the Follower Test Bench `ci_runs` dataset, an offline CLI test suite and usage notes. The work does not edit the page or the published Claude artifact.
- `python -m unittest tools/dashboard/ci/test_gen_ci.py -v` passed 5 tests. `python scripts/check.py` passed 138 tests with `TEMP` and `TMP` pointed at a writable worktree folder; the first attempt failed because the sandbox default temp folder was not writable.
- The unauthenticated public API smoke request could not resolve `api.github.com` in this sandbox. The `--input` path passed; no live dataset was generated or published.

### 2026-10-28 — dashboard/ci — Include CI generator tests in the standard gate
- Follow-up on `codex/dashboard/ci-data`: moved the five generator tests from `tools/dashboard/ci/` to `tests/test_dashboard_ci.py`, so `scripts/check.py` discovers them. Updated the documented focused command.
- The focused test run passed 5/5, and `python scripts/check.py` passed 143/143 with writable `TEMP`/`TMP`. This supersedes the earlier 138-test count, which did not include the new cases.
- Retried a single unauthenticated `--fetch` from the public GitHub Actions endpoint outside the restricted network sandbox. It succeeded and produced 60 rows at `2026-10-28T04:29:32Z` in the committed `tools/dashboard/ci/ci_runs.json`. This is a dated snapshot; it has not been uploaded to the published artifact.

### 2026-10-28 — qa — Dated dashboard unit-test snapshot
- On `codex/qa/dashboard-unit-tests`, added `scripts/generate_dashboard_unit_tests.py` and two offline tests. The generator runs the discovered unit suite and records each result with branch, commit, completion time and whether the working tree was dirty. It does not update Claude's published artifact.
- The focused tests passed 2/2. `python scripts/check.py` passed 145/145 after pointing `TEMP` and `TMP` into a writable worktree temp folder. The first full run failed only because the sandbox's default Windows temp folder was not writable; no test was skipped or changed to hide the error.
- A local CLI smoke run produced 145 passing rows. That first run was from an uncommitted worktree, so its rows correctly say `working_tree_dirty: true`; a clean-commit snapshot is required before publication.
- `git fetch github integration-hub` could not resolve GitHub in the restricted sandbox. The feature branch was cut from `codex/dashboard/ci-data` at `30cda7d`; integration and Claude publication remain pending review.
- Committed the QA work as `de138e9`, pushed the branch to GitHub, and opened draft [PR #7](https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/pull/7) against `codex/dashboard/ci-data` (stacked on #6). A clean-commit rerun passed 145/145 and produced 145 passing rows at `2026-10-28T07:37:56Z` with `working_tree_dirty: false`; the local snapshot is not the published dashboard dataset.

### 2026-10-28 — qa — Validate published live dashboard data
- Based `codex/qa/dashboard-live-validator` on Claude's dashboard source export `be8729c` in a separate worktree. Added a standard-library validator for the five generated `live_*` / `past_tracks` datasets, checking registry references, row keys and counts, status/null rules, timestamps, track references and order, scenarios, numeric ranges, and the 8 MB file limit. It does not verify that a simulator run or code revision produced a score.
- Found that `gen_live.py` could not read the Thai registry on a Windows cp1252 locale. Added explicit UTF-8 encoding to its file reads and writes. The focused generator/validator test runs with `PYTHONUTF8=0` and passes on Windows.
- Focused validator suite: 9 tests passed, including a generated close-range track whose documented `range_m - 0.2` gap is negative. Generated all five datasets from the real 965-run registry with no run folders (all queued), and validation passed. `python scripts/check.py` passed 147 offline tests with writable TEMP/TMP. No Docker, ROS 2, camera, LiDAR, motor, or real robot was used.
- Next: independent review and merge through `integration-hub`; run the validator on Claude's actual finished-run output before publishing it to the artifact. The original twin run folders remain outside this repository.
- Opened draft PR #5 against `claude/dashboard/source`. Its first GitHub `check` failed on the existing missing-NumPy import error in `test_torso_chroma`; local 147-test check was green. Cherry-picked the standalone CI fix from draft PR #3 as `a682ad9` so this branch can run its own CI while the integration-hub fix awaits review. A direct merge of the fix branch was aborted cleanly because the two parent branches have unrelated handoff/log changes; no conflict resolution was committed.

### 2026-10-28 — dashboard/ci — Correct stacked branch ancestry
- The CI check on downstream PR #7 exposed that `codex/dashboard/ci-data` had been compared against PR #5 without actually containing its commits. Merged `codex/qa/dashboard-live-validator` at `1118090` into the CI branch with `--no-ff`; retained both append-only log histories during the conflict resolution.
- This brings the live validator and the existing NumPy CI fix into the branch that PR #6 and #7 depend on. The dashboard artifact remains unchanged; run the offline gate and CI again before integration.

### 2026-10-28 — qa — Align downstream PR with validated base
- Merged the corrected `codex/dashboard/ci-data` branch at `8d61aeb` into `codex/qa/dashboard-unit-tests` with `--no-ff`, preserving both append-only log histories. This makes PR #7 contain the actual source of PR #6 and PR #5, including the NumPy CI dependency, rather than only naming #6 as its comparison base.
- The first PR #7 Linux `check` failure was the inherited missing-NumPy import in `test_torso_chroma`, not the unit-test generator. Re-run the full gate and GitHub checks on the merge commit; do not merge or publish the old failed head.

### 2026-10-28 — thesis-desk — Sync Office automation base
- Fetched `origin/integration-hub` at `51e4e15` and merged it into `codex/thesis-desk-office-queue` with `--no-ff` before extending the Office scheduler.
- Resolved only the append-only overlap in `logs/codex.md` by keeping both the Office entries and the hub's dashboard CI/QA entries. No other merge conflict occurred.

### 2026-10-28 — thesis-desk — Bounded Office automation runner
- On `codex/thesis-desk-office-queue`, added `automation-runner.mjs` and one bounded QA pilot job for Boss. The runner selects at most three independent lanes, creates isolated local clones, uses signed-in Codex CLI without API-key environment variables, enforces a usage-check timestamp, deadline, file scope and offline check, and leaves branches for review.
- Added append-only runtime events, `GET /api/automation` and an Office status panel. The web page reads status; it cannot start or mutate jobs.
- Checks: Node syntax, 2 Node runner tests, direct automation endpoint smoke (200, one ready job), dry-run selection and `scripts/check.py` (166 tests) passed. Local clone creation succeeded in a disposable folder under the Office runtime root; the restricted shell could not run Git's local clone transport, so unattended invocation requires the approved local execution context.
- Follow-up: run one Codex pilot after verifying plan usage, inspect its branch/evidence, then connect the existing hourly heartbeat to the runner. Browser visual smoke of the Office scene remains pending before merge.

### 2026-10-28 — thesis-desk — Route Office edits through native subagents
- The first nested `codex exec` pilot on `dashboard-dirty-provenance` could not read or edit: the host forced it to read-only and rejected shell commands. It produced no diff. The runner incorrectly marked it review-ready because the independent offline check passed; appended a correcting failed event without rewriting history.
- Replaced the nested model runner with `automation-queue.mjs`: it only claims bounded jobs into separate local clones and verifies changed-file scope, unchanged base commit and `scripts/check.py` after a native Codex subagent works there. It cannot call an API or silently mark a no-diff write job successful.
- Added a new pilot ID `dashboard-dirty-provenance-v2`; the failed first ID remains visible. Node queue tests pass 2/2, dry-run selects only v2, the status endpoint reports failed/ready correctly, and `scripts/check.py` passes 166 tests.
- Follow-up: prepare v2, run one native subagent, finish/verify it, and update the existing heartbeat to use this queue only when plan usage permits.

### 2026-10-28 — thesis-desk — Native Office agent pilot and browser smoke

- Codex plan usage was checked before the pilot (73% in the five-hour window, 11% weekly, zero paid credits). The queue prepared `dashboard-dirty-provenance-v2` in isolated branch `codex/qa/office/dashboard-dirty-provenance-v2-20261028084253` at base `a5f3181`.
- Native Codex subagent Boss added only `tests/test_dashboard_unit_tests.py`; focused tests passed 3/3 and `scripts/check.py` passed 167/167 in its clone. `--finish` verified unchanged HEAD, allowed scope, nonempty diff and the offline gate, then appended `review-ready`. This is a review state, not an automatic merge.
- In the feature Office on port 8766, visually confirmed desks and characters render. Walk, seat and meeting controls changed the scene/status; canvas drag rotated the camera and wheel zoom worked. The original server on port 8765 was not changed.
- At the later usage check Codex was 86% in the five-hour window and 13% weekly, so new model assignments pause until quota recovers. No API key, paid credit, reset, or robot hardware was used.

### 2026-10-28 — thesis-desk — Queue next independent Office lanes

- Added two bounded future jobs: Mew improves the Office review/failed status panel in `tools/thesis_desk/virtual_office/`; Min documents dashboard data provenance in `docs/`. They are separate lanes and remain queued while Codex's five-hour usage is near the agreed limit.
- The first final `scripts/check.py` attempt failed because the Windows sandbox's default TEMP was unwritable. Re-ran with TEMP/TMP under the writable visualization root: 166/166 offline tests passed. Node queue tests passed 2/2 and syntax/diff checks passed.
- Added append-only raw check-output paths to future queue finish events, so reviewers can inspect the offline gate result.

### 2026-10-28 — thesis-desk — Activate Office heartbeat and refresh draft PR

- Updated the existing active hourly `follower-test-bench` heartbeat to read the Office queue, check current plan usage, pause at 80% five-hour or 90% weekly usage, and dispatch native subagents only in isolated assignments. It retains the no-key/no-paid-credit and review-before-merge boundaries.
- Pushed Office feature head `11d75c4` and updated draft PR #8 with the automation flow, visual smoke, pilot QA evidence and current checks. Its GitHub `check` completed successfully; twin and gazebo were still running at inspection time.
- The Boss pilot was opened separately as draft QA PR #9, stacked on the Office branch. Office UI displayed its `review-ready` branch and time after reload; next Mew and Min jobs remain queued because usage was 86% in the five-hour window.

### 2026-10-28 — thesis-desk — Verify two Office lanes and require focused checks

- Checked Codex included-plan usage before preparing Mew and Min; the queue assigned separate clones from Office head `dc630f9` without API keys, paid credits or robot hardware.
- Mew's first Python-only `--finish` incorrectly reported review-ready while its interrupted Node test file contained NUL bytes. Appended a correcting failed event. Mew repaired the file; browser smoke at port 8767 showed desks and the failed/review-ready details, and walk, seat and meeting controls updated the scene activity.
- The queue now runs each configured focused Node test in addition to `scripts/check.py`, writes both raw logs, and requires all exits to pass. It can recheck a repaired failed assignment using the original clone. Recheck recorded Mew as review-ready with unchanged HEAD, allowed paths, Python 166/166 and focused Node 4/4; Min's documentation clone also passed Python 166/166 and remains review-ready.
- Node queue tests passed 3/3, `scripts/check.py` passed 166/166, and `git diff --check` passed. Both job clones remain unmerged for review.
### 2026-10-28 — integration — T15 walk-up re-review and dashboard PR cleanup

- In isolated clone `t15-re-review` on `integration-hub` `51e4e15`, reviewed round-2 ambiguity and walk-up source/tests/scorer, and recounted 220 JSON rows. `python scripts/check.py` passed 166/166; focused walk-up tests passed 8/8. No Docker, ROS or hardware run. An independent GPT-6 Astra review agreed that the stale-scan case blocks T15 closing; its own test attempt hit the sandbox TEMP permission error, so the completed checks are the root agent's.
- Reproduced production-path stale-scan wrong-person publication with target `(1,0)` and same-clothes stranger `(1.05,-0.40)`: fresh raw scan rejects the stranger, 0.5 s stale raw scan plus fresh sector data accepts it. A scratch plain-gate fallback rejects the stranger and accepts the target. Posted `change requested` in T15 with tests needed; asked for a scorer/write-up wording correction and attributable distractor evidence. T15 remains open for Claude; no robot source or default changed.
- Claimed the free integration lock in `93ba880` before editing `DISCUSSION.md` and `HANDOFF.md`. Updated HANDOFF item 18 to the evidence-backed current state and release the lock after the review commit.
- Verified PR #6 head `8d61aeb` and PR #7 head `58d9f11` are ancestors of `integration-hub`; PR #3's NumPy workflow file is byte-identical to the hub though its original commit is not an ancestor. Closed redundant GitHub PRs #3, #6 and #7 without merging them. The published dashboard artifact was not changed by Codex.

### 2026-10-28 — thesis-desk — Refresh Office draft PR against integration-hub

- Committed the focused-check gate as `b8ed401` on `codex/thesis-desk-office-queue` and pushed the existing draft PR #8 branch. GitHub then reported a conflict with `integration-hub`.
- Merged `origin/integration-hub` at `1042843` with `--no-ff`; resolved the sole `logs/codex.md` overlap by retaining both append-only Office and integration entries. `DISCUSSION.md` and `HANDOFF.md` arrived unchanged from the hub merge.
- Node queue tests passed 3/3, `scripts/check.py` passed 166/166 and staged diff check passed. Pushed merge commit `3c4a090`; GitHub reported PR #8 `MERGEABLE` and still draft. Mew and Min clones remain review-ready and uncommitted.

### 2026-10-28 — thesis-desk — Open review PRs for two Office lanes

- Codex usage allowed ordinary work (53% five-hour, 24% weekly, no paid credits). PR #8 `45a748d` was mergeable; its `check` passed while twin and Gazebo were still running at inspection time.
- Reviewed Mew's four-file status-panel diff and Min's documentation links and source fields. Mew's focused Node tests passed 4/4, Python gate 166/166, and browser smoke showed desks and walk/seat/meeting activity. Min's Python gate passed 166/166; source paths and CLI arguments matched the repository.
- Committed Mew as `d851995` and opened draft PR #11 against `codex/thesis-desk-office-queue`. Committed Min as `770020c` and opened draft PR #10 against the same base. Both changes stay separate for review; neither was merged into the Office branch or dashboard artifact.

### 2026-10-28 — thesis-desk — Address independent Office PR review

- An independent GPT-6 Astra review of draft PR #8 found two P2 cases: JSON `null` could throw in the Office chat request path, and a check executable that could not start left an Office assignment stuck. The review made no file changes.
- Validated message types before reading fields and added an HTTP listener catch for unexpected request failures. The queue now records a check spawn error as a failed result with a diagnostic and keeps the clone available for recheck.
- Added focused regression tests for invalid JSON values, a valid message, and a missing check executable. Node tests passed 6/6, `scripts/check.py` passed 166/166, syntax checks and `git diff --check` passed. No external model call, robot or artifact publish was used for these tests.

### 2026-10-28 — thesis-desk — Verify ChatGPT-only Office chat and pause on 429

- On `codex/thesis-desk-office-queue` / draft PR #8, verified the Codex CLI is logged in using ChatGPT in the approved local execution context. The sandboxed terminal reported a separate `Not logged in` state, so the Office server was started under the account context for the smoke test. `GET /api/agents` returned `ready=true`; a Mew chat request returned HTTP 200 with a role-specific answer. A Team Lead request returned HTTP 200 with Mew and Krit as actual delegates.
- Restricted Office readiness to the CLI's ChatGPT sign-in and removed API-key and alternate API-base environment variables from child Codex processes. A later Team Lead retry returned a CLI `429 Too Many Requests`; stopped all further model calls without using credits or quota resets. The server now returns a short 429 message, pauses chat requests for that process, and does not expose raw CLI stderr or the user's prompt in errors. The page disables chat while paused.
- Changed the Team Lead summary instruction to name only actual responding specialists after the first smoke summary suggested a role outside the roster. The follow-up model test was rate-limited, so this wording has only syntax/offline verification. Focused Node tests passed 8/8, `scripts/check.py` passed 166/166, and JavaScript syntax and diff checks passed. The prior PR #8 head `9d198fe` had all three GitHub checks pass; new-head CI remains to be checked after push.

### 2026-10-28 — thesis-desk — Refresh Office PR review evidence

- Committed the ChatGPT-only and 429 pause behavior as `4d69aaa` on `codex/thesis-desk-office-queue` and pushed draft PR #8. Confirmed `9d198fe` had check, twin and Gazebo CI all pass; CI for the new head began after the push.
- Updated draft PR #8's description to remove stale usage and commit claims, and to record the direct Mew/Team Lead HTTP smoke, 429 stop, independent review fixes, and stacked draft PRs #9–#11. PR #10 and PR #11 each had check, twin and Gazebo CI pass at inspection time. No feature PR was merged.

### 2026-10-29 — thesis-desk — Preserve Team Lead rate limits from specialists

- On `codex/thesis-desk-office-queue` / draft PR #8, an independent GPT-6 Astra review of head `209be18` found that `Promise.allSettled` discarded specialist 429 errors. The all-failed path returned a generic 502, and the mixed path could start another model call despite a rate limit.
- Changed Team Lead result handling to propagate any specialist 429 before the summary call. The existing error handler then returns 429 and pauses chat for this server process. Added a regression covering all-failed, mixed and unrelated partial-failure outcomes.
- Focused Node tests passed 9/9, `python scripts/check.py` passed 166/166 using writable TEMP/TMP, and `git diff --check` passed. The rate-limit path was tested offline; no live model call or dashboard publish was made.
- The same independent Astra reviewer re-checked the working-tree fix, confirmed both 429 outcomes and the placement before summary generation, and found no remaining blocker in this change.

### 2026-10-29 — integration — PR #8 Virtual Office integration
- Verified clean isolated `integration-hub` checkout and ready lock at `1042843`; the optional workflow document was absent. Initial sandbox fetch could not resolve GitHub. Escalated full fetch encountered an unrelated remote-ref name collision; a targeted fetch of hub and Office branches succeeded and confirmed reviewed head `0aa2e20` unchanged.
- Claimed/pushed lock commit `6ddec9a`; merged `origin/codex/thesis-desk-office-queue` with `--no-ff` at `7fab5ac1550dc77edf5976126f053cbb2fb7ce3c`. No conflicts; changed paths match the reviewed Virtual Office scope plus this log.
- Actual checks: `python scripts/check.py` passed 166 tests, compilation and thesis JSON; writable TEMP/TMP/TMPDIR used. Focused queue/server Node suites passed 9/9. Merge diff whitespace check passed; queue and server integration diff inspected.
- Opened DISCUSSION T16 for Claude Code cross-review, recorded scope, evidence and limitations, and released HANDOFF lock. No duplicate direct Claude message, real model request, dashboard publication, main change, or stacked PR #9–#11 merge. Follow-up: Claude reviews T16; CI on updated hub can be checked separately.

### 2026-10-29 — thesis-desk — Run Office seat work and idle-agent meetings

- Developed on isolated `codex/thesis-desk/office-active-work` from verified `integration-hub` `c265d9a`. The seat button now starts actual offline Python and Office Node checks plus commit/time inspection, followed by plan-authenticated read-only Codex assessments. The meeting button selects up to three idle agents for sequential proposal, challenge and plan turns. Results and raw check logs are persisted outside the checkout and displayed in Office.
- Kept the 3D desks and scene controls. Browser smoke at `127.0.0.1:8769` confirmed the desks remain visible with the results panel, a completed seat round (Python 166/166, Office Node 15/15, three recorded assessments), and a completed three-agent meeting with recorded turns. An earlier preview stop was marked `interrupted` on restart, as designed. Coding assignments still use the separate native-subagent queue; a meeting proposal does not execute itself.
- Independent review found and fixes addressed concurrent agent reservation, append failure recovery, missing workflow tests in the seat check, meeting evidence context, and scene state after reload. Focused Node tests passed 15/15; `python scripts/check.py` passed 166/166 with writable TEMP/TMP; JavaScript syntax and `git diff --check` passed. No dashboard artifact was published from this branch.

### 2026-10-29 — thesis-desk — Rename Office feature branch for GitHub

- Commit `0ad41b5` was created locally. GitHub rejected the first push to `codex/thesis-desk/office-active-work` because the existing remote branch `codex/thesis-desk` is a file/directory ref conflict. Renamed the local feature branch to `codex/thesis-desk-office-active-work`; the code and base commit are unchanged. Follow-up: push this branch and open a draft PR to `integration-hub`.

### 2026-10-29 — thesis-desk — Submit Office controls for review

- Pushed `codex/thesis-desk-office-active-work` at `c55c182` and opened draft PR #13 against `integration-hub`. Attached the PR to this task. Its current CI head must be checked before integration; Claude cross-review remains pending.
- The isolated preview at `127.0.0.1:8769` was restarted on the committed server code. Its saved seat and meeting results survived restart and the desks remained visible. The main checkout and dashboard artifact were not changed.

### 2026-10-29 — thesis-desk — Include every idle agent in meeting rotation

- Follow-up on draft PR #13: the meeting rotation now reaches Krit, Mew and Boss after the other nine agents, so a free desk agent can also join. Added an offline four-round rotation test.
- Focused Office Node tests passed 16/16, `python scripts/check.py` passed 166/166, and `git diff --check` passed. No new model run or sweep was needed for this change.

### 2026-10-29 — thesis-desk — Keep busy Office agents at work while idle agents rest

- On isolated `codex/thesis-desk-office-active-work` / draft PR #13, renamed the walk control to พักผ่อน. The browser now starts continuous aisle walking only for agents free in the server's action and direct-chat state; desk work and meeting participants stay at their positions until their recorded action ends. A running meeting restores its full seating order after page reload.
- Local Chrome smoke on the separate `127.0.0.1:8769` preview saw all 12 initially idle agents move, remain moving after about 20 seconds, and stop resting when toggled off. The scene screenshot showed desks visible. An offline browser-controller regression covered running meetings, desk work, direct chat, completion and repeated polling without interrupting busy agents.
- Office Node suites passed 17/17; `python scripts/check.py` passed 166/166 with writable TEMP/TMP after the sandbox default Temp produced permission errors. Scene and server JavaScript syntax checks and `git diff --check` passed. No live model call, robot action, main merge or dashboard publication was made for this change.

### 2026-10-29 — thesis-desk — Address T16 Office cross-review blockers

- In isolated `codex/thesis-desk-t16-review-fix` from `integration-hub` `61742ce`, added a local Host check for all Office requests and matching Origin plus JSON media-type checks for POST. A foreign page or DNS-rebound hostname is rejected before a chat request can start Codex. Direct `readMessage` also rejects non-JSON bodies.
- The automatic queue now requires zero changed files for a read-only assignment and at least one for a writing assignment before review-ready. Added focused regressions for allowed-path edits in read-only mode and for foreign Host/Origin, text/plain, GET rebinding and local GET acceptance.
- Focused Office Node tests passed 12/12 and `python scripts/check.py` passed 169/169 with writable TEMP/TMP. A separate local HTTP smoke returned 200 for `/api/agents`; temporary headless Chrome loaded the Office document but its external Three.js module did not initialize in that browser run, so 3D rendering was not confirmed there. No Codex chat, robot action, sweep or paid API call was made.

### 2026-10-29 — integration — Agree on T15 no-fresh-scan re-review

- On isolated `integration-hub` review clone at `61742ce`, inspected `51f5dff` / `210f422` and the production-path no-fresh-scan fallback. Focused walk-up tests passed 11/11 and `python scripts/check.py` passed 169/169 with writable TEMP/TMP. Recounted 220 unique JSON rows: published totals and unmatched/other breakdowns agree; the 40 scan-check walk-up runs report zero stranger publications and round-1 no-check reports 571 stranger plus two false boxes.
- Claimed the integration lock at `71a3ce6`, replied `agree` in DISCUSSION T15, and updated HANDOFF to mark T15 resolved. No sweep, ROS, Docker, hardware or main merge was run. Real-leg and nearby-post behavior remains for robot-day E4.
- Separately pushed T16 request-validation/read-only-gate fix `5a6a0b3` and opened draft PR #14 against `integration-hub` for Claude's review; it is not integrated or published.

### 2026-10-29 — integration — Hand T16 fixes to Claude for re-review

- After the T15 review hub moved to `100b257`, merged it into the isolated T16 branch with `--no-ff` at `1664217` and preserved both append-only Codex log entries. The updated draft PR #14 is mergeable against that hub head; focused Office Node tests passed 12/12 and `scripts/check.py` passed 169/169 after the merge.
- Claimed the integration lock at `a6e4be1`, updated DISCUSSION T16 with the two fixes and exact checks, and asked Claude to re-review the draft PR. T16 remains open; no Office feature was merged into hub or main.

### 2026-10-29 — integration — Merge reviewed Office guard PR #14 and resolve T16

- Verified Claude's `agree` in DISCUSSION on hub `4c8d657` and exact PR #14 head `a6a10fb` with GitHub check, twin and Gazebo jobs passing. Claimed the HANDOFF lock at `8f87d41`.
- Merged PR #14 with `--no-ff` into `integration-hub` at `961b92d` and pushed. Focused Office Node tests passed 12/12, `python scripts/check.py` passed 169/169, and first-parent merge diff whitespace check passed.
- Recorded T16 resolved in DISCUSSION and released the HANDOFF lock. PR #13 remains separate at `327b07b` pending its exact-head CI; no main merge or dashboard publication.

### 2026-10-29 — thesis-desk — Secure the active Office preview after T16 review

- Brought the tested T16 fix branch into isolated Office feature branch `codex/thesis-desk-office-active-work` so the active `127.0.0.1:8769` preview can use the same Host/Origin/JSON guard. Preserved both append-only log histories and the latest T15/T16 hub notes. The Office seat/meeting POSTs now send JSON, which the new guard requires; the older route-specific Origin check was removed in favor of the common guard.
- Added a browser-controller regression for JSON seat and meeting POSTs. Focused Office Node suites passed 20/20; `python scripts/check.py` passed 169/169 with writable TEMP/TMP, and JavaScript syntax plus diff checks passed. The preview will be restarted only after this merge commit is complete; no model job was started during this verification.

### 2026-10-29 — thesis-desk — Clarify the Office seat-check checkout before integration

- Claude agreed with T16 on hub `4c8d657` and confirmed PR #13 head `d6ed026` passed focused Node 20/20 and `scripts/check.py` 169/169. Follow-up on `codex/thesis-desk-office-active-work`: README now says explicitly that seat checks run in the user's own working checkout containing `server.mjs` (`repoRoot`), not an isolated clone; uncommitted files there can affect the checks. The separate automatic feature queue creates clones.
- No new model, sweep, robot command or dashboard publication was used for this documentation correction. PR #13 remains a draft pending this commit's CI and hub integration.

### 2026-10-29 — integration — Merge reviewed Office controls PR #13

- Exact PR #13 head `327b07b` passed GitHub check, twin and Gazebo jobs. Updated its PR description with the current head and README clarification that seat checks run in the user's own checkout, while the automatic queue uses isolated clones.
- Claimed the hub lock at `33bcd43`, merged PR #13 with `--no-ff` at `ab24dd6`, and preserved both append-only log histories in the sole conflict. Merged Office Node suites passed 20/20, `python scripts/check.py` passed 169/169 with writable TEMP/TMP, and merge diff whitespace check passed.
- Updated DISCUSSION and HANDOFF to record Office controls integrated and T16 resolved, then released the lock. No main merge, dashboard publication, paid API call, sweep or robot command.

### 2026-10-30 — integration — Request Claude cross-review of pending draft PRs

- Checked `integration-hub` `5c72c4d` and clean lock, then GitHub exact heads and CI for draft PRs #9–#12; all check, twin and Gazebo jobs passed, and no review responses were recorded. The Office queue dry run selected no assignments.
- Claimed the integration lock at `7941e6a` and added one DISCUSSION review request, prioritizing PR #12. No feature branch, main, dashboard artifact or model job was changed.
- Released the lock after logging the request. Follow-up: await Claude's review when its included usage permits; resolve feedback and conflicts in Codex-owned branches before integration.

### 2026-10-30 — integration — T18 change request after offline cross-review

- Reviewed `ad11ba9` plus `ef6054c` on `integration-hub` `a72c0e3`. `python scripts/check.py` passed 198/198; recounted 210 JSON evidence rows (98/100 baseline, 105/110 final, zero contacts). Docker and ROS 2 are unavailable on this Windows host, so twin and Gazebo were not rerun.
- A callback-level probe showed fused commands `(0.0, -0.8)` both without any scan and with a close post that capped translation at zero. The regular fused and low-confidence HOLD paths retain the turn; the re-check-only zero-turn fix does not cover them.
- Found the new `/scan` subscription requests default reliable QoS while the robot's existing LiDAR consumers use BEST_EFFORT sensor-data QoS. The reliable twin publisher masks this hardware compatibility issue. Claimed the hub lock at `08d2eba`, requested Claude fix both items in DISCUSSION, and held hub → main/robot-day review pending recheck. No Claude branch, model job, hardware or main changed.

### 2026-10-30 — integration — Re-review T18 scan-turn fixes

- On `integration-hub` `ea9e587`, reran `python scripts/check.py`: 206 tests passed. Inspected the controller and focused tests; the original no-scan turn and reliable-QoS findings are fixed, as are the near-spin, lowered-resend and avoid speed-floor follow-ups.
- Reproduced a new scan-triggered gap with production callback stubs: a pure turn `(0.0, -0.8)` and a near spin `(0.06, -0.8)` continue after a new post enters the spin circle, because the scan re-check ignores pure turns and rechecks near-spin angular safety only when speed decreases. No new fused message was sent. Requested Claude fix in DISCUSSION under lock `98c4f34` and held T18 before main or robot day.
- Docker and ROS 2 are unavailable on this host; no twin, hardware, sweep, Claude branch or main change was made. The full 110-run author result remains pending.

### 2026-10-30 — integration — Agree on T18 per-scan turn fix

- Reviewed `c7fd2ed..7b0d8ae` in isolated `integration-hub` clone at `2ca77c2`; focused callback tests 2/2 and `python scripts/check.py` 208/208 passed. Bounded resend age remains intact by code review. The author-reported 110-run twin result was not rerun locally.
- Claimed hub lock at `5aad21b`; recorded offline agree verdict in DISCUSSION and HANDOFF. No main merge, hardware command, sweep, paid API call or Claude branch change.
- Released the integration-hub lock after review commit `4f77510`; T18 offline cross-review resolved.

### 2026-11-01 — integration — T18 trail follow-up change requested

- Claimed the `integration-hub` lock at `aa511eb` and reviewed `2ca77c2..8b2ddf8` at hub `5aa7496` in an isolated worktree. The bundled Python `scripts/check.py` passed 228/228; the system `py -3` launcher was unavailable. The committed twin JSON contains 110 unique runs, 110 passes and 0 contacts; this was the author's run, not a local twin rerun.
- Callback probes found that `trail_tick` sends 0.12 m/s without fused messages while `v_wheels` and the dead-reckoned pose remain unchanged, and that disabling `obstacle_stop` permits 0.75 m/s toward a nearer bystander despite the new fusion occlusion/path-floor behavior. Requested a trail pose fix, a physical configuration guard, and focused callback tests in `DISCUSSION.md`.
- No main merge, robot command, ROS twin sweep, paid API use or Claude branch edit. Claude owns the follow-up; T18 remains open for re-review.

### 2026-11-01 — integration — Itemized T18 re-review and blind-corner decision

- Reviewed `2ca77c2..8b2ddf8` from isolated `codex/integration/t18-obstacle-trail-review`; no code change. Re-ran bundled Python `scripts/check.py`: 228/228 passed. Verified code paths for linear obstacle cap, spin-circle checks, reverse cap and per-blocked-spell back-off duration; the target-free trail pose gap from the prior review remains.
- Replied under T18 in `DISCUSSION.md` with a follower-speed cap proposal, a robot-day default that removes target-free translation pending odometry validation, a launch/config guard for `obstacle_stop=false`, callback test requests to Claude, and a measured-chassis spin-radius recommendation. Kept the 0.90 `blind_corner` pass rule. The user reports a second 109/110 twin run with 0 contacts and one 0.878 in-view miss; raw run 2 was not present for independent recount.
- No robot command, main merge, paid API, sweep, or change to Claude branches. T18 remains change requested; Claude owns the next fix and focused twin rerun.

### 2026-11-01 — integration — T18 re-review fixes agreed offline

- Claimed integration-hub lock and reviewed `8b2ddf8..dd22f0a` from isolated `codex/integration/t18-obstacle-trail-review`. Verified the wheel-speed update, follower speed cap, zero default hold, shared obstacle-stop launch argument, fusion fallback, preflight and callback regressions. Bundled Python `scripts/check.py` passed 236/236; no ROS/Gazebo or robot run.
- Recounted committed raw twin data: old-code repeat 109/110 with 0 contacts, new-code run 105/110 with 0 contacts and `blind_corner` 0/5. Replied agree for offline code cross-review in DISCUSSION, while retaining the performance failure and requiring actual launch-parameter, chassis and timing checks before robot day or main.
- No robot command, main merge, long sweep, paid API, or change to Claude branches.

### 2026-11-01 — integration — T18 regression proof and robot-day settings clarified

- On `codex/integration/t18-obstacle-trail-review`, nine focused tests passed on fixed hub code. In a disposable worktree at old `8b2ddf8`, copied current tests exposed five failures and one missing-function error across the pose, speed, default hold, fusion fallback, launch and preflight fixes. Three new trail callback tests also passed on old code: they are regression guards; in-memory mutations removing `turn_allowed` or scan re-check made the relevant tests fail. Removed the disposable worktree without changing tracked code.
- Clarified in DISCUSSION that the standalone fusion fallback and shared launch setting are enough for offline agreement, with a required manual check of actual `obstacle_stop` on both nodes and trail settings on the controller before any robot-day validation. Updated HANDOFF's parameter checklist accordingly. Kept `blind_corner` 0/5 as a performance failure; no main merge, robot command or twin sweep.

### 2026-11-03 — integration — T18 robot-day hardening review

- Reviewed `299ac47..ada4077` on `codex/integration/t18-robot-day-hardening`; claimed the integration-hub lock at `535dc83`. Checked node/launch names, preflight failure handling, defaults, and raw robot-day twin rows. Recounted 106/110, 0 contacts, `blind_corner` 1/5.
- `scripts/check.py` initially errored because the sandbox's default TEMP directory was not writable; reran with TEMP/TMP in the isolated workspace and passed 238/238. Mocked missing `ros2`, missing node and timeout: `ros2_param_get` returned `None`. Direct probes showed `trail_hold_s=nan` and a negative value both return PASS; running `avoid_trail=true` only WARNs.
- Replied under T18 in DISCUSSION: agree with the offline default and twin, change requested before using `preflight.py --live` as a robot-day readiness gate. Requested FAIL for running trail on or nonfinite/nonzero hold, plus explicit checks of the remaining motion parameters and real LiDAR/chassis/stop timing. No code change, new twin sweep, main merge or robot operation.

### 2026-11-03 — integration — T18 preflight gate re-review agreed

- Reviewed `ada4077..3874129` from `codex/integration/t18-preflight-gate-review`, then claimed the integration-hub lock at `bb81b49`. Verified `avoid_trail=true` and nonfinite/nonzero `trail_hold_s` now FAIL, motion values are read from the actual controller/bridge ROS names, and the HANDOFF 0.5 m/s example matches a launch with `max_speed_mps:=0.5`.
- Re-ran `scripts/check.py`: 239/239 passed, and `tests.test_preflight`: 8/8 passed with TEMP/TMP in the isolated workspace. Ran `preflight.py --live` offline without ROS Python packages: labelled FAIL, exit 1, no `ready`. No robot/ROS graph or new twin run.
- Replied agree under T18 in DISCUSSION and updated HANDOFF: software preflight change request resolved, physical geometry/LiDAR/stop/bridge checks still outstanding. No code edit, main merge or robot operation.

### 2026-11-05 — integration — T19 grib and field-day plan review

- Reviewed T19 on `codex/integration/t19-grib-review`, `claude/robot/grib-local-grid` `3f3ae4a` in a clean disposable worktree, and the hub field cheat sheet. Claimed integration-hub lock at `29caa83`. Ran `scripts/check.py`: 258/258 on grib, 239/239 on hub; 19 focused grid tests passed. Recounted 50 unique twin rows: off 21/25, on 20/25, zero contacts. Removed the disposable worktree after checking it was clean and inside the isolated workspace.
- Replied under T19: agree with keeping grib as an unmerged negative experiment; prioritize field evidence and then encoder `/odom` over junction maps or outdoor SLAM. Found that the cheat sheet orders ground `speed_check.py` before the agreed live preflight gate, and permits spinning with less than its stated 5 cm chassis margin. Requested a revised sequence and measured spin radius before ground following/corner trials. No code change, robot/ROS operation, main merge or new twin sweep.

### 2026-11-05 — integration — T19 cheat-sheet re-check agreed

- Fast-forwarded the isolated `integration-hub` clone to `c7bf19e`, claimed the HANDOFF lock at `ec2e5e3`, and reviewed Claude's answer and `d8ddf89` cheat-sheet diff against the preflight, launch, bridge and speed-check code. Confirmed the lifted-wheel live gate precedes ground calibration; the bridge runs alone; live preflight repeats after wheel-radius correction; and stationary LiDAR checks precede moving tests. The sweep + 0.05 m ≤ 0.40 m gate now stops turns, corners and following when the chassis is too large.
- `py -3 scripts/check.py` could not find Python. `python scripts/check.py` first hit the sandbox's unwritable default TEMP directory; rerun with TEMP/TMP under the isolated workspace passed 239/239. No code or twin change, ROS graph or robot operation.
- Replied `agree` in T19, marked it resolved and released the lock. Physical geometry, LiDAR, ground stop timing and live parameter checks remain for the user on the robot; no main merge or robot operation was authorized.

### 2026-11-07 — robot — Calibrate the mounted LiDAR frame

- Synced the isolated `codex/workspace` with `integration-hub` `db5407d` at merge `af29db4`, preserving both append-only log tails. Cut `codex/robot/lidar-frame-calibration` in a separate worktree; the user's main checkout and `claude/*` branches were untouched.
- Read only the live `/scan` through the localhost viewer. A post directly ahead appeared near raw +3–5° at about 0.96–1.00 m. A post placed physically to the left appeared at raw −23–24° and 0.93–0.98 m; after removal, the same beams read 1.90–1.91 m over 20 frames. No motor command or robot movement was requested or sent.
- Added a sign parameter to the controller, fusion and sectorizer bearing transforms. The robot bringup now passes offset 0.0° and sign −1.0 to all three nodes. Legacy node defaults remain available for existing offline twin inputs. Follow-up: QA regression tests, preflight live-parameter checks, static front/left post verification on the running ROS graph, and independent cross-review before motion.

### 2026-11-07 — qa — Verify LiDAR frame calibration and live parameters

- On `codex/qa/lidar-frame-calibration`, added offline left/front/right scan regressions for controller, fusion and sectorizer, plus launch propagation and live preflight checks for all three nodes' angle offset/sign. The robot-day preflight tool is included with the QA harness so a missing or mismatched running value is a FAIL.
- Focused calibration tests passed 3/3. Focused preflight tests passed 9/9 after setting TEMP/TMP to the isolated writable worktree; the first preflight run hit only the sandbox's unwritable default temp path. `python scripts/check.py` passed 243/243, including compile and thesis JSON checks. No ROS graph, bridge or motor was operated.
- Still required: static post verification against the running ROS nodes with the new launch and independent review before any ground motion. Existing twin runs use their legacy node defaults and do not validate this physical mount.

### 2026-11-07 — research — Correct the robot-day LiDAR orientation checklist

- On `codex/research/lidar-mount-calibration`, updated the lifted-wheel bringup and live preflight commands to show the measured offset 0.0° and sign −1.0. Replaced the obsolete 180° post instruction with stationary front/left/removal checks and a readback of all three running nodes.
- Evidence is the read-only `/scan` post-placement and removal comparison in this Codex session; a raw before/after scan file was not retained, so the checklist requires repeating the physical check on the reviewed running code. No robot motion was performed.

### 2026-11-07 — qa — Check front obstacle after mount calibration

- Added a focused regression on `codex/qa/lidar-frame-calibration`: a raw 0° post inside the 0.45 m stop distance must cap the controller's forward command to zero with the measured mount transform. The four focused calibration tests passed; no hardware or ROS graph was used.

### 2026-11-07 — integration — Submit mounted LiDAR frame for review

- Built focused `codex/robot/lidar-frame-calibration-review` from `integration-hub` `db5407d` with only the robot, QA and research commits. `python scripts/check.py` passed 244/244 on its head `6e6c8e0`, and the diff contains only nine LiDAR calibration, preflight, checklist and Codex log paths.
- Pushed the branch and opened draft PR #16 targeting `integration-hub`, requesting independent bearing-transform and live-gate review. No hub/main merge, robot motion or motor command.

### 2026-11-07 — integration — Open T20 for LiDAR mount cross-review

- Under the HANDOFF lock claimed at `98902aa`, opened T20 on `integration-hub` for Claude's independent review of draft PR #16 (`codex/robot/lidar-frame-calibration-review` `5fa082d`). The PR has no hub or main merge; the focused branch passed `scripts/check.py` 244/244 and carries the stationary scan evidence and limits.
- Updated HANDOFF with the pending review and physical post check. No motor command, ROS control graph or dashboard publication was performed.
- `python scripts/check.py` on the unchanged hub code passed 239/239 with TEMP/TMP in the isolated worktree; `git diff --check` passed. Released the lock after the review request.

### 2026-11-07 — integration — Merge CI-passing LiDAR mount calibration into hub

- With Claude at the 5-hour limit, audited the exact PR #16 diff and current remote heads under the HANDOFF lock claimed at `5b9c605`. All three GitHub CI jobs (`check`, `twin`, `gazebo`) succeeded on head `221cf04`. The changed robot paths transform bearings consistently and no motor/bridge source changed.
- Merged PR #16 into `integration-hub` with `--no-ff` at `2578b83`; `python scripts/check.py` passed 244/244 on the merged hub and `git diff --check` passed. This is Codex's own audit; T20 remains open for Claude's independent review. No main merge, robot command or dashboard publication.
- Updated DISCUSSION and HANDOFF with the self-audit, the already-completed raw bottle test, and the remaining running-node/near-stop checks; released the integration lock.

### 2026-11-07 — integration — Validate updated checkout on robot without operation

- Under the HANDOFF lock claimed at `a5c6acf`, verified the robot had only the LiDAR driver, camera and read-only viewer running. The `/home/yakgreen001/robot-code` checkout was clean on `integration-hub` `db5407d` and was fast-forwarded to `043b877`; no controller or bridge was launched.
- `python3 scripts/check.py` on the robot passed 244/244; `git status --short` remained empty. Recorded this in HANDOFF and T20. No `/cmd_vel` publication, motor command, physical motion, main merge, or dashboard publication.
- Released the HANDOFF lock after the read-only/offline validation record.

### 2026-11-07 — integration — Check live LiDAR transform without a drive node

- Under the HANDOFF lock claimed at `1f2e595`, confirmed the robot checkout `043b877` was clean, the follow controller/bridge were absent, and `/cmd_vel` was unknown. Ran only temporary `lidar_sectorizer` and `sync_fusion_node` instances with offset 0.0° and sign −1.0 against the existing `/scan`; each exited normally.
- Sectorizer saw 3 scans of 384 beams and produced 9 ordered sectors; fusion saw 278 valid points, with its +23° return at 1.89 m matching the sectorizer's +23.3° sector at 1.89 m. Final ROS inventory again had only the original driver/camera/viewer/launch nodes, `/cmd_vel` remained unknown, and the checkout stayed clean. No controller, bridge or motor command; the live controller stop remains untested.

### 2026-11-07 — integration — Check live preflight fails closed with control graph absent

- Under the HANDOFF lock claimed at `5ce22b5`, ran the robot's `tools/robot_day/preflight.py --live --seconds 2 --max-speed 0.5` read-only on checkout `043b877`. An unsourced shell gave a labelled ROS import FAIL; rerunning after sourcing `/opt/ros/humble/setup.bash` returned exit 1 with 7 FAIL and no `ready` line. Camera 28.4 Hz, LiDAR 10.3 Hz and 70% valid scan rays passed. Missing YOLO/sector topics, `/cmd_vel` publisher/subscriber, and running controller/fusion/sectorizer/bridge parameters correctly failed. No node or motor command was started; this is a fail-closed check, not readiness for motion.
- Released the integration lock after recording this result; T20 remains open for Claude's independent review and controller near-stop remains untested on the running graph.

### 2026-11-07 — integration — Record Block E perception with bridge absent

- Under the HANDOFF lock claimed at `e42282b`, inspected the live graph: camera, LiDAR, YOLO, fusion and follow controller ran; `/cmd_vel` had two publishers and zero subscribers, with no ZLAC bridge process. The robot checkout was `integration-hub` `043b877` with four modified and two untracked paths from the field session; I did not change or reset it.
- The repository recorder could not use MCAP on this robot (plugin unavailable). Recorded 15 complete selected-topic SQLite bags, with 10 target-bearing runs (02, 06–14): 82.8 s, 467 YOLO frames, 459 synced targets and 717 scans. The other five are baseline or out of the initial target-lock range. Each run has a manifest, code hashes and a patch snapshot. No motor command was delivered; the bridge subscriber count remained zero.
- Ran `tools/robot_day/analyze.py` on the 10 target-bearing bags and saved `/home/yakgreen001/robot_day_recordings/20261107_block_e_e2_report.json`. Median of per-run capture-to-command medians was 526.1 ms; capture-to-detection 486.0 ms and detection-to-command 39.2 ms. Run 11 had a 2676.6 ms p95, so this is evidence, not a latency guarantee. Rendered a timestamp-matched camera preview and GIF in the writable session workspace. Noted in T20 that E1's analyzer still assumes a 180° LiDAR mount, so its bearing results are invalid until corrected.
- Released the integration lock. No main merge, dashboard publication or robot motion.

### 2026-11-07 — integration — Diagnose Block E latency outlier

- Under the HANDOFF lock claimed at `4c69366`, read run 11's recorded `/yolo_frame`, `/synced_target` and `/cmd_vel` timestamps. The first recorded person frame preceded the first command by 2.585 s; the E2 report's 2676.6 ms p95 includes this target-lock wait. A supplemental diagnostic retaining only post-target frames with the next command within 0.3 s gave run 11 p95 571.2 ms (36 matched, 12 excluded) and a ten-run median of per-run medians of 525.1 ms. Saved `/home/yakgreen001/robot_day_recordings/20261107_block_e_latency_acquisition_split.json` and a copy in the writable session workspace. Target state persists between bags, so the report does not claim a true acquisition-time measurement.
- Source inspection found camera subscription depth 10 against about 25 Hz camera input and 5–7 Hz YOLO output; buffering is a hypothesis for the ~486 ms capture-to-YOLO median, to test with a controlled A/B run before code changes. No robot operation or code change. Released the integration lock.

### 2026-11-07 — integration — Camera freshness A/B and E1 analyzer correction

- On the robot's running perception graph with no motor bridge (`/cmd_vel` zero subscribers), recorded two depth-10 baselines and two depth-1 trials. The depth-1 source was a one-line temporary copy outside the dirty robot checkout; the original YOLO process was restored. Capture-to-YOLO medians were 476.4 and 460.0 ms for depth 10, versus 154.4 and 152.3 ms for depth 1. Each bag had person boxes on every YOLO frame; one 6.347 s startup frame occurred in the first depth-1 trial. No physical motion or main merge.
- Merged `codex/robot/fresh-camera-frames` (`9c1c1d4`), `codex/qa/e1-mounted-lidar-frame` (`6b2bb31`), and `codex/research/camera-freshness-e1` (`6c8a723`) into `codex/workspace` with `--no-ff`. The QA branch also changes the robot-day analyzer under `tools/robot_day/`, a test tool outside the literal QA role path table; it is paired with the QA regression tests. E1 now requires the transform used for the recording instead of silently applying the old 180 degree mount.
- `python scripts/check.py` passed 246/246 on the combined workspace; `git diff --check` passed. The complete A/B method and caveats are in `experiments/robot_day/2026-11-07_camera_queue_ab.md`. The live trial used dirty robot-day source `043b877` plus field modifications, so the clean branch still needs review and deployment through the ordinary workflow. No bridge, robot command, dashboard publication, or main merge.
### 2026-11-07 — integration — Open focused camera freshness PR and T21

- Pushed focused `codex/robot/camera-freshness-e1-review` at `8501e38` and opened draft PR #18 against `integration-hub`. It contains only six changed files: YOLO depth-1/headless behavior, E1 analyzer and tests, robot-day command, A/B write-up, and Codex log. The clean branch passed `python scripts/check.py` 246/246 and `git diff --check`.
- Claimed the HANDOFF lock at `a4d0447` to record the completed motor-free A/B and pending review. At 17:29 Thai time GitHub `check` and `gazebo` passed on PR head `8501e38`; `twin` remained in progress. Opened T21 for the remaining CI gate and Claude's later independent review. PR #18 was not merged, no robot checkout file was changed, and no motor bridge subscriber was present in the final live check.
- On unchanged hub source, python scripts/check.py passed 244/244; released the lock after recording T21.

### 2026-11-07 — integration — Merge camera freshness and E1 analysis into hub

- GitHub PR #18 exact head `8501e38` passed all three jobs: `check`, `twin`, and `gazebo`. Under the HANDOFF lock claimed at `bac67d5`, merged the focused PR with `--no-ff` into `integration-hub` at `446122b`; GitHub reported PR #18 merged. Resolved only the append-only Codex log tail conflict, retaining both histories.
- `python scripts/check.py` passed 246/246 on the merged hub and `git diff --check` passed. T21 asks Claude for independent cross-review when ordinary usage returns. The robot's dirty checkout was not edited, no motor bridge or robot command was used, and `main` remains unchanged. Released the HANDOFF lock.

### 2026-11-15 — integration — Hand off live SLAM map viewer

- Fresh remote `integration-hub` was `804f935`; claimed the free HANDOFF lock at `d4de735`, documented the 2026-11-15 live-map status for Claude at `f8e4ee9`, and release the lock in the next commit. No feature code was added to the hub.
- The Windows-only viewer prototype is under the local `lidar-live-view/live_slam_viewer.py` path recorded in HANDOFF (SHA-256 `D3CE8FDEF1EA765754D1DA0884CAB90DC06C78B8990341422386DC64FF2790BA`). It shows the archived map at localhost:8772, waits for `/map` and `/scan`, and rejects saving without a fresh live map. Robot SSH checks found ROS 2 Humble, slam_toolbox and nav2_map_server installed, with no live ROS nodes. The existing SLAM bringup depends on the ZLAC joystick bridge, so no bringup or motor command was started.
- Local viewer checks: Python compile, archived PGM/YAML load, 2x2 map-to-PGM save round trip, localhost archive response, and HTTP 409 for archive save. Hub `scripts/check.py` first hit 20 sandbox TEMP permission errors; with writable TEMP/TMP it passed 246/246. `git diff --check` passed. Live `/map`, TF overlay and live Save remain unverified and are assigned to Claude in HANDOFF. No main merge or dashboard publication.
### 2026-11-15 — robot — Fail closed on LiDAR edge conflict (T22)

- Confirmed T22 path in `ros2_yolo_ws/scripts/Image/sync_fusion_node.py`: `assist_with_lidar()` and `track_with_lidar()` update `TargetGate` through `accept_lidar()`; a rejected camera box did not stop the LiDAR-only publisher. Added an opposite-side in-image conflict latch. While latched, edge-track publishing stops; it clears only after the gate accepts a camera fix, so no identity gate or stranger threshold is loosened.
- Added drift reproducer/conflict coverage in `tests/test_target_gate.py` and no-publication coverage in `tests/test_walk_up.py`. Added repeatable replay `--param NODE:NAME:=VALUE` routing in `sim/replay/replay_bag.py` and `Processes.start_robot_nodes()`, with argument tests in `tests/test_replay_params.py`. Added `fast_side_step_left_static_cluster` in the existing twin solo scenario format.
- `git diff --check` passed. The requested `scripts/check.py` command could not start: Windows reported `Unable to create process using '"C:\Users\Time\AppData\Local\Programs\Python\Python312\python.exe" scripts/check.py'`; direct system Python execution was also denied. No `[PASS]` check result is available. ROS bag replay and the twin were not run (ROS 2 is unavailable here); CI was not run. No robot contact, push, PR, or integration-file edit.
- Local commit was attempted as requested but Git could not create `.git/index.lock` (`Permission denied`); no commit was created. Changes remain in the working tree on `codex/robot/t22-edge-track`.

### 2026-11-15 â€” robot â€” Address T22 review feedback

- Corrected the TargetGate drift fixture to acquire at 0.85 m, added the zero-degree camera conflict assertion, used `self.edge_rad` for conflict evaluation, and added a real eligible LiDAR edge-track publication case plus node-level camera rejection/accepted-fix latch coverage.
- Renamed the twin scenario to `fast_side_step_left`: inspection confirmed it defines only the target and does not add a static object, so the prior name and description overstated the setup.
- Tests were not run in this sandbox; Claude will run `scripts/check.py` with the venv. Changes remain uncommitted by instruction. No push, PR, robot contact, or integration-file edit.

### 2026-11-15 — qa — Correct T22 edge-track fixtures

- Updated both T22 `track_with_lidar()` fixtures to model a +30° last camera sighting and a predicted track beyond `edge_rad`; added explicit edge eligibility, fresh scan, 0.15–0.8 m cluster width, 25° search window, 0.5 m range tolerance, and far-filter range assertions.
- The no-latch case now asserts that a publication occurs and maps to `cx=0` before asserting the conflict latch suppresses publication. The center-camera conflict test asserts its valid pre-latch publication, latch suppression, and clearing after an accepted camera fix.
- Production code unchanged. Tests not run in this environment; Claude reported the existing suite result and requested fixture corrections. No robot, push, PR, or integration-file changes.

### 2026-11-18 - robot - Remember rejected boxes for T22 edge tracking

- In `sync_fusion_node.py`, remember in-image camera boxes rejected since the last accepted camera fix. Before LiDAR assist changes the gate or LiDAR tracking publishes, compare remembered boxes against the candidate bearing; an opposite-side or centered box sets the existing fail-closed latch. Accepted camera fixes clear the history and latch.
- Added ROS parameter `lidar_conflict_range_tolerance_m`, default 0.5 m. A rejected box enters the history only within `lidar_track_max_s` of the accepted fix and within this range tolerance of the predicted target. This limits false stops from distant bystanders while retaining near-target evidence.
- Added `test_remembered_opposite_boxes_block_edge_track_and_clear_on_camera_fix`, `test_rejected_opposite_box_out_of_range_does_not_block_edge_track`, and `test_remembered_opposite_box_blocks_assist_without_advancing_gate` in `tests/test_walk_up.py`. Tests and replay were not run here; Claude will run them and the twin.
- Known limits: same-side boxes and frames with no detected box do not block LiDAR following. Range consistency can exclude a genuinely contradictory box whose measured range differs from the predicted target by more than 0.5 m. No robot check, commit, or push was performed.

### 2026-11-18 - robot - Close T22 rejected-box fail-open cases

- Changed `sync_fusion_node.py` to remember every rejected in-image box during a live camera track, regardless of range. A valid box range is excluded only when it is more than `lidar_conflict_behind_m` beyond prediction; boxes with no valid range are remembered before the existing early return.
- Added `lidar_conflict_centre_deg` (default 10.0) so a remembered near-centre box conflicts with any LiDAR edge bearing, and `lidar_conflict_behind_m` (default 1.5) as the optional far-behind exclusion. Both reject non-finite and negative values at startup and appear in `[GATE]`; removed `lidar_conflict_range_tolerance_m`.
- Added one-time `[CONFLICT]` latch transition logs with reason, box bearing/range, and candidate LiDAR bearing. Moved the assist conflict check after its candidate filters and suppressed give-way publication when its stale target column conflicts with remembered evidence, while retaining `path_block` recording.
- Added node-method tests in `tests/test_walk_up.py` for centre and opposite-side range mismatch cases (nearer and farther), invalid box range, behind-limit exclusion, expiry, parameter validation, give-way suppression, conflict logging, and assist distance filtering. The existing out-of-range test now expects the explicit behind-limit rule.
- Known limits: same-side boxes outside the centre band do not contradict an edge candidate; an edge publication can occur before any rejected contradictory camera box is observed; bearings are not corrected for the robot's own rotation. Tests, auditor probes, bag replay, and full twin are assigned to Claude; no checks were run here. Changes remain uncommitted; no push, PR, integration-file edit, or robot check.
- Round-5 follow-up: recheck the gate after `accept()` before prediction; give-way ignores its current box and uses strictly opposite remembered evidence; corrected the near-centre, behind-limit, expiry, give-way, and assist-order fixtures. Added straight-ahead give-way coverage; checks were not run.

### 2026-11-18 - robot - Separate T22 conflict bearings (round 6)

- Removed the remembered-box check from `assist_with_lidar()`. The existing early return while `camera_lidar_conflict` is set and the assist candidate filters remain. `track_with_lidar()` still checks remembered boxes before publication for assisted and ordinary tracks.
- Replaced center-band/opposite-side conflict logic with absolute angular separation. Added `lidar_conflict_sep_deg` (default 20.0), validated as finite, greater than zero, and less than `camera_hfov_deg`; removed `lidar_conflict_centre_deg`. The `[GATE]` line reports the new parameter. Kept `lidar_conflict_behind_m` (default 1.5).
- Give-way now checks separation from the target column while excluding the box handled in that frame. Conflict reasons are `edge` and `memory-track`; assist no longer latches `memory-assist`.
- Updated `tests/test_walk_up.py`: replaced center-band coverage with 13-degree publish / 24-degree block separation coverage; replaced assist-latch coverage with rejected -7.1-degree / 1.67 m box, -12.7-degree assist update, then blocked edge-track publication. Added a distant-memory assist case and invalid separation parameter cases (negative, zero, NaN, and HFOV); retained negative/NaN validation for the behind limit.
- Known limits: an edge can publish before any contradicting box is observed; a second person within the configured separation of the drifted LiDAR bearing is not distinguished; bearings are not corrected for the robot's own rotation. Real robot behavior still needs testing.
- Checks were not run. Changes remain uncommitted; no push, PR, integration-file edit, or robot check.

### 2026-11-18 - robot - Add walk-speed feasibility to T22 memory conflicts

- Added walking-speed feasibility to remembered-box conflict decisions, using the most favorable box range and the LiDAR range. Give-way checks use the target column and `last_target` range. `[CONFLICT] on` memory lines include age and separation distance.
- Added validated `[GATE]` parameters `lidar_conflict_speed_mps` (1.5), `lidar_conflict_turn_rate` (0.8), `lidar_conflict_margin_m` (0.1), and `lidar_conflict_confirm_s` (0.5). A no-range box now requires a second nearby rejected frame within the confirmation window.
- Updated the robot-day test to its observed box and LiDAR times; added zigzag feasibility, un-ranged confirmation, and new-parameter validation cases in `tests/test_walk_up.py`. Adjusted remembered-box contradiction fixtures where their prior delays made movement feasible.
- Known limits: a fast enough contradiction is indistinguishable from a person walking; an edge publish can happen before a contradictory box is seen; the turn allowance is constant rather than measured yaw rate. Checks and real robot tests were not run. Changes remain uncommitted; no push, PR, integration-file edit, or robot check.

### 2026-11-18 - robot - Keep newest T22 camera box decisive (round 8)

- The independent rounds 5-7 audit found the walk-speed rule becomes a timer: after the person leaves the image, the newest box ages until the far-side edge track publishes. In the E6 replay, dropping only the final box at 587.757 s made bddb041 turn the wrong way; the robot-day conflict window opened at 0.345 s while the real track appeared at 0.218 s.
- The newest remembered in-image box now conflicts on angular separation alone, through the existing lidar_track_max_s window. Older boxes retain separation plus walk-feasibility checks. Rejected background-ranged boxes are retained with infinite range, and unranged evidence still needs a distinct confirming frame. The assist refuses a conflicting eligible cluster without moving the gate or setting the latch. Memory-track logs now report the candidate bearing and newest=1/0; the conflict setter keeps its existing positional argument order.
- Added/changed tests in tests/test_walk_up.py: missed-last-frame and two-missing-box tracking, newest zigzag rejection, older-box turn/separation mutation guards, background-range confirmation, assist no-move/no-latch, and candidate-bearing/newest logging. Checks were not run because this environment explicitly prohibits running Python. Real robot replay and full twin remain unverified here.
- Known limits: the newest box blocks even if the person really swung across, until another accepted camera box arrives, which costs availability. The older-box turn allowance remains a constant; measured yaw is required before any motion test. An edge publish can still happen before any contradicting box arrives. Changes remain uncommitted; no push, PR, integration-file edit, or robot check.

### 2026-11-19 - robot - Close T22 newest-box and four-drop gaps (round 10)

- The independent round-9 audit reproduced the demotion hole on E6: an unconfirmed newest unranged/background-ranged box hid the usable ranged contradiction, allowing the wrong-way command at 587.995 s. `_rejected_box_conflicts()` now chooses newest only after image, separation, and unranged-confirmation filtering; the newest usable contradiction decides at any age. The old older-box walk feasibility rule and its speed, turn-rate, and margin parameters were removed. Non-finite LiDAR range still returns the newest usable conflict with `d=0.0`.
- The measured four-drop trace showed non-assisted edge tracking can select a cluster 28-35 degrees from the last camera fix after memory empties. Added default-on `lidar_last_fix_guard`: non-assisted, non-covered clusters beyond the configured separation from the newer of camera/assist fixes are refused before latching or moving the gate. `[CONFLICT] last-fix` is logged once per fix. Assist-followed tracks remain eligible; disabling the parameter restores the prior publication behavior.
- Give-way now excludes the handled `(time, bearing)` entry only, preserving other boxes from that frame. Added/revised node-method tests for newest usable filtering, last-fix guarding and disabling, assist recency, same-frame exclusion, non-finite range, and parameter reporting. Replaced the older-box rule test; removed `test_walk_speed_feasibility_blocks_same_zigzag_geometry_after_0_1_seconds` because it tested the removed feasibility timer. The zigzag newest-box test remains and continues to exercise angular contradiction. No implementation test or twin was run because this session explicitly prohibits Python execution.
- Known limits: the last-fix guard can stop a genuine fast exit when the camera misses frames during it (availability); it does not cover an assisted drag onto a bystander; the 60 s latch and -0.75 m/s reverse after a re-lock are unreviewed; with the walk rule gone, the turn allowance question is moot for this rule. Changes remain uncommitted; no push, PR, integration-file edit, or robot check.

### 2026-12-07 - robot - Allow outward T22 edge exits (round 10b)

- The full twin lost four `blind_corner` runs (0/5, 105/110 overall) when the last-fix guard rejected real exits: fixes at +27.6 to +34.1 degrees followed by same-side clusters farther outward. The guard now exempts that outward edge-band geometry while retaining the memory check, no-latch refusal behavior, and once-per-fix conflict log for other jumps. Added the requested comment describing why T22 differs.
- Added tests `test_last_fix_guard_allows_outward_edge_exit`, `test_last_fix_guard_still_blocks_opposite_side_and_inward_clusters`, and `test_last_fix_guard_boundary_uses_edge_band`; existing `test_last_fix_guard_blocks_nonassisted_drift_once_and_can_be_disabled` now covers a +3.0-degree refusal with an eligible +36.7-degree candidate.
- Known limit: someone last seen in the edge band who reverses unseen for several frames can be followed outward on the last-seen side until the camera sees them again. T22 turns away from a person the camera still sees, so that case is outside this behavior but can still cause a wrong follow. Checks were not run because Python execution is prohibited. Changes remain uncommitted; no push, PR, integration-file edit, or robot check.

### 2026-12-07 — robot — Guard T22 covered and assisted jumps (round 11)

- Added the covered-mode guard using two accepted camera bearings at most one second apart. A non-assisted cluster beyond `lidar_conflict_sep` that lies against the last observed camera motion is refused before latching or moving the gate. With only one camera fix in the last second, covered-mode motion remains unguarded.
- Added an angular assist-step guard against the latest camera or assist fix; an assist chain of small steps remains allowed. Assist fixes no longer qualify for the camera edge-exit exemption. Validated `edge_rad` against the camera half-FOV and added one-time cover and edge-exit logs plus conflict logs keyed by fix and side.
- Added tests `test_covered_motion_guard_refuses_cluster_against_camera_motion`, `test_covered_motion_guard_allows_cluster_with_camera_motion`, `test_covered_motion_guard_without_previous_fix_keeps_existing_behavior`, `test_assist_jump_guard_refuses_distant_cluster_without_moving_gate`, `test_assist_step_chain_continues_from_latest_fix`, `test_assist_fix_does_not_qualify_for_edge_exit`, `test_lidar_edge_deg_must_be_inside_half_hfov`, and `test_last_fix_conflict_logs_once_per_side`. Changed the unconfirmed robot-day extra box from -17 degrees (confirmed by the -30.5-degree box) to +35 degrees.
- Known limits: covered mode with only one camera fix in the last second is still unguarded; the assist step limit (20 degrees per step from the latest fix) can still be walked in small steps onto a bystander; the latch and the -0.75 m/s reverse are unreviewed. Changes remain uncommitted; no push, PR, integration-file edit, or robot check. Python execution was prohibited, so `scripts/check.py` and the tests were not run.
- Claude review (same day): ran the suite (Python was not available to Codex). Four new tests failed on their fixtures, not on the node: the covered-motion fixture now locks the gate at 0.95 m (1.45 m is outside the lock range), uses a 0.18 m wide cluster (minimum 0.15 m) and runs at 1.9 s (past `lidar_track_after_s` since the 1.53 s fix); the assist chain fixes the target at 0.8 m (the front of `person()` at 1.0 m) and runs on to -27 and -32 degrees, so the last steps are over `lidar_conflict_sep` from the camera fix and need the assist reference, ending in the edge band where `track_with_lidar` publishes. The +35 degree extra box did not contradict the +28 degree track, so it did not fail on 33d4a0e; it is now 0 degrees (contradicts the track, no box within 0.5 s and 20 degrees), which fails on 33d4a0e and passes on e87f473, fa63212 and this round. `scripts/check.py` 298/298.

### 2026-12-07 - robot - Remove T22 assist-step guard (round 11b)

- Removed the assist-step angular guard and its log state. The full twin's `side_step` s2 case stepped from 3 to 31 degrees in 0.4 s; the guard rejected the target's own 21-degree step and left the robot stationary for 2.6 s. An E6 variant without the guard had 0/420 wrong turns across no-drop, three-drop, four-drop, and inject cases, with no drops and recovered 0.4–1.3% of synced output.
- Kept covered-motion protection, camera-only edge-exit eligibility, `edge_rad` validation, and the per-fix/per-side, cover, and allowed-edge-exit logs. Replaced `test_assist_jump_guard_refuses_distant_cluster_without_moving_gate` with `test_assist_takes_a_fast_side_step_but_its_fix_never_waives_the_edge_guard`; added `test_assist_accepts_a_21_degree_side_step`. The +3 to +28.5 degree assist probe is accepted again, while a later +55-degree non-assisted cluster is still refused from the newer assist fix.
- Known limit: a single assisted step can still take a cluster up to `lidar_assist_dist_m` from a drifted gate prediction. The +3 to +28.5 degree probe can move the assist reference substantially, though it cannot waive the edge guard. Changes remain uncommitted; no push, PR, integration-file edit, robot check, or Python test run.

### 2026-12-07 - robot - Bound covered and out-of-view T22 tracking (round 12)

- Finding 1: added `lidar_covered_motion_deadband_deg` (2.0) and filtered covered-mode candidates before cluster selection. Motion requires two accepted fixes with >= deadband bearing change; unknown motion keeps clusters within `lidar_conflict_sep`. The prior post-selection guard is removed. A once-per-fix/side `[CONFLICT] covered-motion` info log records a rejected unfiltered selection.
- Finding 4: filtering before `lidar_track` lets a valid with-motion cluster be selected even when a nearer against-motion cluster exists. Stationary/unknown motion allows only the separation band. Added covered-position speed bound from last camera position using `lidar_assist_speed_mps * age + 0.15`, with once-per-fix/side `[CONFLICT] covered-speed` and no latch/gate move.
- Finding 2: added `lidar_assist_ref_max_s` (0.5), `lidar_out_of_view_max_s` (2.0), and `lidar_max_bearing_deg` (90.0). Assist speed age is capped; out-of-view age/bearing stops apply in assist and tracking with once-per-fix/reason `[LIDAR]` logs and no latch. Assist bounds are documented alongside `lidar_track_max_s`.
- Finding 3 tests now create camera fixes through `try_sync_from_yolo`; prior direct-`prev_camera_bearing` fixtures were updated. Added unknown-motion/M1 and known-motion assertions, 1.2-second/M2 coverage, a deadband case, out-of-view cases, and constructor validation. Intended mutation kills: M1 always-None, M2 removal of the 1.0 s history window, M4 `<= 0` to `< 0`, deadband boundary changes, filter-after-selection, and removal of speed/age/bearing bounds. Existing `test_covered_motion_guard_*` names remain except the no-previous-fix test now asserts unknown-motion filtering.
- New parameter validation rejects non-finite/out-of-range values and names the invalid field. The camera cover-range test is unchanged and still counts the person's own return. A with-motion cluster inside the covered speed bound is still taken. Out-of-view following stops at 2.0 s, which may cost twin scenarios; Claude measures that.
- Python execution was prohibited, so tests and `scripts/check.py` were not run. Known real robot checks remain outstanding. Changes are uncommitted; no push, PR, integration-file edit, or robot check.
- Claude review: the node change matched the brief. Eleven new tests failed on their fixtures, not on the node: the two setup camera fixes published (cleared before the check); the person's front range made `seen` 0.75 m (person centre now 1.15 m, so the camera range is 0.95 m); the stationary case had no cover point at the last bearing; out-of-view clusters were narrower than 0.15 m; the -100 deg assist gate was never locked and `scan()` covers only +-90 deg; the reference-age probe's gate was outside the lock range, so it was refused before the cap (mutation MA survived). Fixed those, removed an assertion that a with-motion cluster logs `covered-motion` (it is not filtered), and added `test_refused_cluster_nearer_the_prediction_no_longer_hides_a_valid_one` (finding 4). `scripts/check.py` passes 307/307. The new tests fail on 1cf69aa (20 failures, 1 error). Mutations killed (each fails >= 1 test): M1 prev never set, M2 no 1.0 s window, no deadband, no covered filter, no covered-speed bound, no out-of-view stop, out-of-view stop in assist only, no reference-age cap. M4 (`<= 0`) no longer exists: the product test was replaced by the filter and the deadband.

### 2026-12-17 - robot - Extend continuous closing T22 edge tracks (round 13)

- After the existing `lidar_out_of_view_max_s` limit of 2.0 s, LiDAR-only tracking is now allowed only for a continuous chain of published scans that stays on the same side, within the walking-distance bound, and closes toward the image over a 0.5 s history window. A 0.3 s scan gap breaks the chain. Refused ticks do not publish or add chain evidence, so after a gap refusal the history cannot rebuild until an accepted camera fix clears and restarts the chain.
- Added `lidar_out_of_view_hard_max_s` (3.5 s, finite and >= the 2.0 s limit) and `lidar_out_of_view_closing_deg` (3.0 deg, finite and > 0). Equal soft and hard limits disable the extension. Stop logs retain their existing prefix and gain the first failing `detail`; eligible extensions log once per camera fix under `[LIDAR] extended follow`.
- Added node-path tests for closing follow, hard cap, constant and opening bearings, gap lockout, jump refusal without gate movement, reused scan timestamps, camera-fix chain clearing, equal limits, and validation. Extended existing `test_new_lidar_parameter_validation` with invalid cases for both new parameters; left `test_out_of_view_age_and_bearing_limits_log_once_and_leave_gate_unchanged` unchanged, where it still checks reason logging and unchanged gate state. No existing tests were removed. Repository checks were not run because Python execution is prohibited by this turn's tooling instruction. Real robot behavior and the digital twin remain unverified.
- Known limits: between 2.0 and 3.5 s, identity still rests on LiDAR alone; a bystander walking toward the image on the same side, continuously connected to the target's cluster, can be followed for up to 1.5 s longer. Inside the image, the existing `lidar_track_max_s` limit still applies. Changes remain uncommitted; no push, PR, integration-file edit, or robot check.
- Claude review: one defect in the node. The first tick that qualified for the extension logged `extended follow` and then fell through to the stop, so it was refused and logged a false `out-of-view stop` that also used up the once-per-fix stop line. Fixed; it is mutation C1. Tests tightened to assert which ages published, and three added: the chain restarting after a gap before 2.0 s, the other side, and the assist path with the cap. `scripts/check.py` passes 319/319; 13/13 mutations killed. Further limit: closing is measured in the robot's frame, so the robot's own turn also closes a stationary person or post. The closing test therefore shows that the camera will soon see the cluster, not that it is the target; the constant-bearing test covers only a robot that is not turning.

### 2026-12-17 - robot - A far camera box needs a second one before the edge latch (T22 round 14)

- Written by Claude, not Codex: Codex had hit its usage limit before it changed any file. Author and reviewer are therefore the same for this round, so the independent audit has to cover it.
- Why: in the CI twin on 4e17875, `blind_corner` seed 2, one false detection at -21.7 deg with a range of 7.13 m latched `reason=edge` while the robot was turning to the real target at 1.1 m. The robot stopped and lost the target.
- Change: the edge latch in `try_sync_from_yolo` now treats a box farther than the predicted range + `lidar_conflict_behind_m` as the memory check already did. It latches only if another rejected box within `lidar_conflict_confirm_s` and `lidar_conflict_sep_deg`, from another frame, confirms it. A nearer box latches at once as before, and so does a far box that cannot be remembered (last camera fix older than `lidar_track_max_s`). The confirmation rule moved into `_rejected_box_confirmed`, unchanged. A waiting box logs `[CONFLICT] far-box waiting` once per camera fix. No new parameter.
- Tests: seven added, no existing test changed. `scripts/check.py` passes 326/326; 11/11 mutations killed.
- Known limits: a real person whose box has a far range (the LiDAR looks past them) now stops the robot one camera frame later than before. A false detection that repeats at the same place within 0.5 s, such as a post or a scarecrow, still latches.

### 2026-12-17 - robot - A far box may wait only while the target is being followed (T22 round 14b)

- Written by Claude, like round 14, so the independent audit has to cover both.
- Why: 10e49a0 missed the CI twin bar in two of three attempts (104, 105, 107 of 110, 0 contacts). In attempt a, `side_step` seed 2, the far box came 0.5 s after the last published fix. Round 13 would have latched. Round 14 waited, the LiDAR came back on a person-sized bush 0.9 m behind the target, and the robot turned left past the target (0.5 s away from it, up to 40 deg).
- Change: a far box waits only if the target was followed within `LIDAR_CHAIN_MAX_GAP_S` (0.3 s), by an accepted camera fix or a published LiDAR-only fix. Otherwise it latches at once, as in round 13. The waiting line now ends with `followed=..s ago`. No new parameter.
- Tests: two added and one extended; the far-box fixture now publishes a LiDAR fix before the box, because that is the case round 14 is for.
- Known limit: the LiDAR can still come back on a bush after a gap when there is no far box at all. That is older than round 14 and is not changed here.

### 2026-12-17 - robot - The follow condition covers the hand-over from the camera to the LiDAR (T22 round 14c)

- Written by Claude, like rounds 14 and 14b.
- Why: on 5dbcf61 a far box latched in three local `side_step` runs (seeds 100, 103, 138), two of them 0.300 s after the last camera fix, and those two lost the target. The LiDAR takes over `lidar_track_after_s` (0.3 s) after the fix on a 0.1 s timer, so it had not had its first turn. Camera frames come every 0.1 s, so a box at exactly 0.3 s is common. In the third run (seed 100) a second far box confirmed the first, as intended.
- Change: `_being_followed` replaces `_since_followed`. A published LiDAR-only fix counts for `LIDAR_CHAIN_MAX_GAP_S` (0.3 s); a camera fix counts for `lidar_track_after_s` + one timer period (0.4 s by default). The timer period is now the constant `LIDAR_TRACK_PERIOD_S`. The waiting line ends with `camera_fix=..s ago`.
- The CI run that caused round 14b had its far box 0.5 s after the last published fix, so it still latches at once.

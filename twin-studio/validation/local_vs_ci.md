# Local runner against the CI twin

Robot code db0cc7b, every scenario, seeds 0-4, `mps` bridge, realism on. Simulation only.
CI rows: GitHub Actions run 48965764105, attempts 1 and 2. Written by `runner/compare_with_ci.py`.

| Set | Passed | Contacts |
| --- | --- | --- |
| CI attempt 1 | 105/115 | 0 |
| CI attempt 2 | 106/115 | 0 |
| local attempt 1 | 104/115 | 0 |
| local attempt 2 | 105/115 | 0 |
| local attempt 3 | 105/115 | 0 |
| local attempt 4 | 107/115 | 0 |
| local attempt 5 | 107/115 | 0 |

Runs with the same pass/fail result:

- CI attempt 1 and CI attempt 2: 112/115
- local attempt 1 and CI attempt 1: 112/115
- local attempt 1 and CI attempt 2: 113/115
- local attempt 2 and CI attempt 1: 113/115
- local attempt 2 and CI attempt 2: 114/115
- local attempt 3 and CI attempt 1: 111/115
- local attempt 3 and CI attempt 2: 112/115
- local attempt 4 and CI attempt 1: 111/115
- local attempt 4 and CI attempt 2: 114/115
- local attempt 5 and CI attempt 1: 113/115
- local attempt 5 and CI attempt 2: 112/115

Median absolute difference per run (the CI pair is the twin's own run-to-run noise):

| Measure | CI 1 - CI 2 | local - CI (all pairs) |
| --- | --- | --- |
| final_gap_m | 0.009 | 0.008 |
| target_visible_share | 0.000 | 0.000 |
| max_abs_target_bearing_deg | 2.500 | 2.688 |
| published | 6.000 | 8.000 |

Passed runs per scenario (of 5):

| Scenario | CI attempt 1 | CI attempt 2 | local attempt 1 | local attempt 2 | local attempt 3 | local attempt 4 | local attempt 5 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| blind_corner | 1 | 1 | 0 | 0 | 1 | 2 | 2 |
| close_pair_same | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| come_back | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| crossing | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| curve_left | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| fast_side_step_left | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| head_on | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| lookalike_after_loss | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| pass_by | 4 | 5 | 5 | 5 | 5 | 5 | 5 |
| shade_crossing | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| shade_side_by_side | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| side_by_side | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| side_by_side_same | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| side_step | 5 | 5 | 5 | 5 | 4 | 5 | 5 |
| stand_aside | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| stop_and_go | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| straight | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| target_loss | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| turn_90 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| walk_0p6 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| walk_1p0 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| walk_up_same | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| zigzag | 5 | 5 | 4 | 5 | 5 | 5 | 5 |

Runs that ended more than 2 m from the target, so the robot lost it for good (scenarios without any are left out):

| Scenario | CI | local |
| --- | --- | --- |
| blind_corner | 6/10 | 17/25 |
| fast_side_step_left | 10/10 | 24/25 |
| side_step | 0/10 | 1/25 |

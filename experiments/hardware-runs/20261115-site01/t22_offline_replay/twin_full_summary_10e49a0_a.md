# Full twin, robot-day configuration

All runs: 104/115 passed, 0 contacts.
Baseline set (22 scenarios x 5 seeds, 6a64669 = 106/110, 0 contacts): 104/110 passed, 0 contacts.

| scenario | passed | contacts | baseline | changed seeds |
| --- | --- | --- | --- | --- |
| blind_corner | 1/5 | 0 | 1/5 | s1 pass (gap 0.517, view 0.904); s3 FAIL (gap 2.404, view 0.325) |
| close_pair_same | 5/5 | 0 | 5/5 |  |
| come_back | 5/5 | 0 | 5/5 |  |
| crossing | 5/5 | 0 | 5/5 |  |
| curve_left | 5/5 | 0 | 5/5 |  |
| fast_side_step_left | 0/5 | 0 | new |  |
| head_on | 5/5 | 0 | 5/5 |  |
| lookalike_after_loss | 5/5 | 0 | 5/5 |  |
| pass_by | 5/5 | 0 | 5/5 |  |
| shade_crossing | 5/5 | 0 | 5/5 |  |
| shade_side_by_side | 5/5 | 0 | 5/5 |  |
| side_by_side | 5/5 | 0 | 5/5 |  |
| side_by_side_same | 5/5 | 0 | 5/5 |  |
| side_step | 3/5 | 0 | 5/5 | s2 FAIL (gap 2.713, view 0.181); s3 FAIL (gap 3.217, view 0.255) |
| stand_aside | 5/5 | 0 | 5/5 |  |
| stop_and_go | 5/5 | 0 | 5/5 |  |
| straight | 5/5 | 0 | 5/5 |  |
| target_loss | 5/5 | 0 | 5/5 |  |
| turn_90 | 5/5 | 0 | 5/5 |  |
| walk_0p6 | 5/5 | 0 | 5/5 |  |
| walk_1p0 | 5/5 | 0 | 5/5 |  |
| walk_up_same | 5/5 | 0 | 5/5 |  |
| zigzag | 5/5 | 0 | 5/5 |  |

Failed runs:

- blind_corner s0: gap 2.881 m, view 0.339, fov_end False, contact False
- blind_corner s2: gap 2.82 m, view 0.343, fov_end False, contact False
- blind_corner s3: gap 2.404 m, view 0.325, fov_end False, contact False
- blind_corner s4: gap 2.907 m, view 0.351, fov_end False, contact False
- fast_side_step_left s0: gap 4.205 m, view 0.53, fov_end True, contact False
- fast_side_step_left s1: gap 4.214 m, view 0.589, fov_end True, contact False
- fast_side_step_left s2: gap 4.232 m, view 0.589, fov_end True, contact False
- fast_side_step_left s3: gap 4.225 m, view 0.583, fov_end True, contact False
- fast_side_step_left s4: gap 4.217 m, view 0.583, fov_end True, contact False
- side_step s2: gap 2.713 m, view 0.181, fov_end False, contact False
- side_step s3: gap 3.217 m, view 0.255, fov_end True, contact False

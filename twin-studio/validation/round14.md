# T22 round 14 against round 13 in the local runner

2026-12-17. Simulation only: the local runner, not the CI twin and not the robot. r13 is 4e17875, r14 is 10e49a0 (not pushed
when this was written). Same seed and attempt on both sides. Rows: `round14/pairs.json`.

## The 13 runs that had a far-box latch on round 13

Each cell: result, share of time the target was in view, final gap. No run touched anybody.

| Run | r13 | r14 | r14 box | r13 latch against the loss |
| --- | --- | --- | --- | --- |
| blind_corner s1 a2 | fail, 0.354, 2.91 m | fail, 0.354, 2.91 m | waited, no latch | after: no target message for 1.1 s, standing still |
| blind_corner s1 a4 | fail, 0.325, 2.80 m | fail, 0.893, 0.53 m | waited, no latch | **before**: still following, 0.39 m/s |
| blind_corner s2 a1 | fail, 0.343, 2.86 m | fail, 0.343, 2.86 m | waited, no latch | after: 3.1 s, standing still |
| blind_corner s2 a2 | fail, 0.336, 2.88 m | fail, 0.336, 2.88 m | waited, no latch | after: 3.0 s, standing still |
| blind_corner s2 a5 | fail, 0.450, 2.85 m | fail, 0.450, 2.85 m | waited, no latch | after: 0.8 s, standing still |
| blind_corner s4 a3 | fail, 0.321, 2.76 m | fail, 0.893, 0.54 m | waited, no latch | **before**: still following, 0.38 m/s |
| blind_corner s4 a4 | fail, 0.351, 2.92 m | fail, 0.351, 2.92 m | waited, no latch | released after 0.1 s; lost 4 s later |
| fast_side_step_left s1 a2 | fail, 0.589, 4.21 m | fail, 0.589, 4.21 m | waited, no latch | released after 0.2 s; lost at 18.0 s |
| fast_side_step_left s1 a4 | fail, 0.755, 0.74 m | fail, 0.755, 0.74 m | waited, no latch | released after 0.1 s; target messages end at 18.0 s |
| side_step s1 a4 | pass, 0.978, 0.53 m | pass, 0.978, 0.53 m | waited, no latch | released after 0.1 s; never lost |
| side_step s3 a3 | fail, 0.280, 3.05 m | pass, 0.974, 0.53 m | waited, no latch | **before**: still following, 0.47 m/s |
| side_step s3 a5 | pass, 0.978, 0.51 m | pass, 0.978, 0.53 m | waited, no latch | released after 0.7 s; never lost |
| shade_crossing s0 a2 | pass, 1.000, 0.54 m | pass, 1.000, 0.54 m | latched as before | released after 0.7 s; never lost |

- **The latch caused the loss in 3 of the 13.** The robot was still receiving and following the target when it latched.
  Round 14 keeps the target in all three. One passes; the two `blind_corner` runs miss the 0.90 in-view rule by 0.007.
- **In 4 the target messages had stopped 0.8-3.1 s before the latch** and the robot was already standing still beside the
  bystander. Round 14 cannot change these. `corner_arc.md` describes that cause.
- In the other 6 the camera released the latch within 0.1-0.7 s and the result is the same. In `blind_corner` s4 a4 and both
  `fast_side_step_left` runs the target was lost later, for another reason.
- In `shade_crossing` s0 a2 the box is not far enough behind the track to wait, so round 14 latches as before.

## 125 paired runs

`blind_corner`, `side_step`, `fast_side_step_left`, `shade_crossing` and `crossing`, seeds 0-4, 5 attempts: 79 passed on
round 13, 81 on round 14, none broke, 0 contacts, nobody else followed. Two more `blind_corner` runs changed from lost to
kept: s0 a5 (passes) and s1 a1 (in view 0.889).

## One thing to look at: old target positions are sent again

When somebody else's box is in the way, `sync_fusion` republishes `last_target` so that the robot gives way
(`try_sync_from_yolo`, the "give way now" branch). That has no age limit, and the value is an image column, so it means a
different direction once the robot has turned. With no latch, a stray box seconds after the loss sends it, and the robot
turns in place at 0.8 rad/s for about 0.3 s, about 15 degrees each time.

| 125 runs each | Round 13 | Round 14 |
| --- | --- | --- |
| Sent more than 2 s after the last camera fix | 5 times in 3 runs | 13 times in 6 runs |
| Robot turned towards the target's side | 5 | 13 |
| Robot turned away from the target, or drove forward | 0 | 0 |

All of them are in `blind_corner`, where the target is always on the left, so the right direction here proves little. It is
older than round 14; the latch used to hide part of it. Example: `blind_corner` s2 a1, 17.6-23.8 s, four turns,
59 degrees in total.

## Together with `avoid_arc`

`blind_corner`, seeds 200-219, 2 attempts. `avoid_arc` is the controller option from `corner_arc.md`.

| | Passed | Lost |
| --- | --- | --- |
| Round 13 | 11/40 | 21 |
| Round 14 | 13/40 | 20 |
| Round 13 + `avoid_arc` | 33/40 | 7 |
| Round 14 + `avoid_arc` | 36/40 | 4 |

The two changes fix different failures and touch different files (`sync_fusion_node.py`, `follow_stop_node.py`).

All 23 scenarios, seeds 0-4, 5 attempts, round 14 + `avoid_arc`: 549/575. On the project's 110-run set that is 110, 110, 109,
110, 110 (round 13: 104, 105, 105, 107, 107; round 13 + `avoid_arc`: 109, 110, 108, 110, 108). 0 contacts, nobody else followed
for 1 s or longer, and no run that passed on either of those two fails here. One `blind_corner` run still loses the target (s1 a3).
The robot passes walking people as close as in `corner_arc.md` (lowest 0.53 m centre to centre).

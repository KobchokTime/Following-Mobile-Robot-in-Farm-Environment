# T22 round 14 against round 13 in the local runner

> **Round 14 is on hold. Nothing on this page is a reason to use it, with or without `avoid_arc`.** The CI twin, which is
> the official result, gave 104, 105 and 107 of 110 in three attempts (bar 106), 0 contacts. In one attempt, `side_step` s2,
> the far box waited at about t = 7.0 s, the robot went on behind a LiDAR track that was not the target, turned away from
> the target for 0.5 s and lost it. Round 13 code latches and stops there. The local runs below did not show this.
> Evidence: T22 report, section "Round 14", commit bad1fad on `claude/test-ssh-humsai-67e424`.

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
round 13, 81 on round 14, no run worse in these 125 local pairs, 0 contacts. Two more `blind_corner` runs changed from lost to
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

All 23 scenarios, seeds 0-4, 5 attempts. The project's 110-run set leaves out `fast_side_step_left`, which always fails.

| | 110-run set, attempts 1-5 | All 575 | Turned away from the target |
| --- | --- | --- | --- |
| Round 13 | 104, 105, 105, 107, 107 | 528 | 11 runs, 4.9 s |
| Round 14 | 104, 105, 106, 107, 108 | 530 | 11 runs, 4.9 s |
| Round 13 + `avoid_arc` | 109, 110, 108, 110, 108 | 545 | 21 runs, 7.2 s |
| Round 14 + `avoid_arc` | 110, 110, 109, 110, 110 | 549 | 21 runs, 7.2 s |

0 contacts. Round 14 + `avoid_arc` has not been run on CI, and it contains the round 14 change that failed there.
`corner_arc.md` explains the extra turns with `avoid_arc`.

## `side_step`, 240 more seeds (5-244), 3 attempts

| | Passed | Lost | Against round 13, run by run |
| --- | --- | --- | --- |
| Round 13 | 696/720 | 24 | |
| Round 14 | 716/720 | 4 | 21 better, 1 worse |
| Round 13 + `avoid_arc` | 688/720 | 32 | 6 better, 14 worse |
| Round 14 + `avoid_arc` | 714/720 | 6 | |

0 contacts.

## The CI failure: the LiDAR follow took a bush for the target

**It also happens on round 13, and it can be repeated here.** `side_step` s160 a2 fails the same way on all four versions
(in view 0.181, final gap 2.62 m, 0.5 s turning away). No far box is involved, and the round 13 and 14 runs are identical:

```
python runner/local_twin.py run --code r13 --scenario side_step --seed 160 --attempt 2 --out DIR
```

After about 0.8 s without a target message, `track_with_lidar` publishes a track at 45 degrees, 1.79 m. The target is at
24 degrees, 0.99 m. Seven messages in a row (t = 7.76-8.36 s) put the track at the same place in the world,
(2.30-2.35, 1.87-1.93), while the target walks from x = 2.52 to 2.76 m. The scenario has a bush at (2.5, 2.2), radius 0.3 m.
The robot turns left towards it at full rate, past the target.

**The failed CI run shows the same bush.** From t = 7.26 s the 12 published ranges (1.98 to 1.47 m) match the distance to the near
side of the bush within 0.05 m. The target's near side was 0.65-0.88 m away, so the track was 0.8-1.1 m too long.

So round 14 did not create this failure. In the CI run it removed a stop that round 13 would have made by chance. Two things
set the bush apart: the track jumps from 0.93 to 1.79 m (here), and it stands still in the world while the target walks.

## What the local runner cannot show

- **Pass counts over seeds 0-4 hide rare failures.** The one below turned up once in 720 `side_step` runs per version.
- **"Followed somebody else" is a weak check.** The simulator matches a published target to a person by image column only. The
  failed CI run counts as 0 s on that check, although the LiDAR track was on something else. `tune.py` now also counts
  turns away from the target, with the rule of the T22 script `round14/wrongway.py`: the same answer on 250 runs, and it
  finds the failed CI run.

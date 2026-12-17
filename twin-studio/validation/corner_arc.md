# `blind_corner`: tuning, and a controller change that fixes most of it

2026-12-17. Simulation only, not the robot. The numbers are from the local runner (`runner/local_twin.py`), except in "CI twin".
Base code: T22 round 13 (4e17875). Change: commit eac329d on `claude/robot/corner-arc`, one new option
`follow_stop.avoid_arc`, **off by default**. No fusion code changed.

## Result

Project bar: at least 106 of 110 runs passed (22 scenarios x seeds 0-4, without `fast_side_step_left`), 0 contacts.

| Seeds 0-4, one column per attempt | 1 | 2 | 3 | 4 | 5 |
| --- | --- | --- | --- | --- | --- |
| Round 13 | 104 | 105 | 105 | 107 | 107 |
| Round 13 + `avoid_arc` | 109 | 110 | 108 | 110 | 108 |

| Seeds never used while tuning | Round 13 | + `avoid_arc` |
| --- | --- | --- |
| `blind_corner`, seeds 200-239, 2 attempts | 19/80 (24 %) | 63/80 (79 %, 95 % CI 69-86 %) |
| The 22 scenarios, seeds 200-209, 2 attempts | 425/440 | 434/440 |
| Contacts | 0 | 0 |
| Runs that followed somebody else for 1 s or longer (by image column only) | 0 | 0 |

No other scenario lost a run in these sets, but `side_step` did on more seeds (below). `fast_side_step_left` fails every time with both versions.

## CI twin

| CI attempt | 1 | 2 | 3 | All | `blind_corner` failed |
| --- | --- | --- | --- | --- | --- |
| Round 13 | 108 | 107 | 107 | 322/330 | 8/15 |
| Round 13 + `avoid_arc` | 109 | 107 | 109 | 325/330 | 4/15 |
| Round 14c (T22 session's runs) | 106 | 107 | 108 | 321/330 | not read |
| Round 14c + `avoid_arc` | 110 | 109 | 108 | 327/330 | 3/15 |

0 contacts. **Every version meets the bar in every attempt, and no difference is statistically clear**: Fisher's exact test
gives p = 0.26 for `blind_corner` and 0.58 for all runs between the first two rows, and p = 0.13 and 0.22 between round 13
and round 14c + `avoid_arc`. The local runner showed a larger gain in `blind_corner` on the same
seeds (20 of 25 failed on round 13, 4 of 25 with `avoid_arc`), because round 13 fails there more often than on CI.

- Round 13: runs [49866847972](https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/actions/runs/49866847972), [49913689407](https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/actions/runs/49913689407), [49913697275](https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/actions/runs/49913697275).
  All 8 failures are `blind_corner`.
- `avoid_arc`: runs [49973493294](https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/actions/runs/49973493294), [49973492934](https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/actions/runs/49973492934), [49973493412](https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/actions/runs/49973493412),
  commit 695310c (eac329d plus the workflow, which passes `avoid_arc:=true`). Failures: `zigzag` s4 in attempt 1 (in view 0.849),
  `blind_corner` s0, s1 and s3 in attempt 2 (target lost, gap 2.8 m), `blind_corner` s2 in attempt 3 (in view 0.875).
- Round 14c + `avoid_arc`: runs [49980567236](https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/actions/runs/49980567236), [49980567382](https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/actions/runs/49980567382), [49980567489](https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/actions/runs/49980567489),
  commit 398846e (a merge of f8ddbc0 and eac329d, which change separate files, plus the same workflow). Failures, all
  `blind_corner`: s1 in attempt 2 (in view 0.897), s1 in attempt 3 (target lost, gap 2.8 m), s3 in attempt 3 (in view 0.897).
  s1 in attempt 3 stopped on a false camera box again: 0.6 s after the last box of the target, one at -35 degrees and
  1.95 m latched `edge`. Round 14c waits only for a box more than 1.5 m beyond the track's predicted range, and this one
  was nearer. In the other two the target was outside the image for 2.8 s at the corner and no stop latched.
  The three runs are in the app as `blind_corner_s1_r14carc_ci3`, `blind_corner_s1_r14carc_ci2` and
  `blind_corner_s3_r14carc_ci3`.
- **No CI run followed somebody else.** By the wrong-range check of `tune.py`, 0 of 330 runs with round 14c + `avoid_arc`
  and 0 of 330 with round 13 + `avoid_arc` followed a distance more than 0.3 m off the target's for 1 s or longer (one
  run of the second set did for 0.5 s, `shade_crossing` s2, and passed). The bystander case of the local runner did not
  happen on CI. The round 13 CI runs were not downloaded.
- **`zigzag` had not failed on CI in the three round 13 attempts.** Locally the two versions are alike: 1 of 205 runs failed on round 13
  and 2 of 205 with `avoid_arc` (seeds 0-4 x 5 and 5-64 x 3), each time on the in-view share, never by losing the target.
- In the round 13 + `avoid_arc` runs the arc was taken in 197 of 345: in all 15 runs of `blind_corner`, `crossing`, `curve_left`, `shade_side_by_side`,
  `side_by_side`, `side_by_side_same`, `side_step`, `turn_90` and `zigzag`, and never in `come_back` or `walk_up_same`.

### Why the five runs failed

**All five stopped on a false camera box, not on the arc.** The simulator adds a person box that is nobody in 3% of the
frames. In these runs it came within 1.5 s of the last box of the real target, who was just leaving the image, so the
robot was following, or about to follow, on LiDAR alone. sync_fusion took it for the target somewhere else in the image
and stopped publishing (`[CONFLICT] on`), and the robot stood still. The LiDAR bearing it gave up was within 5 degrees
of the real target in every run.

| Run | Stopped at | Rule | False box | LiDAR / true bearing | After the stop |
| --- | --- | --- | --- | --- | --- |
| `blind_corner` s0, attempt 2 | 12.6 s | `edge`, one box | -34 deg, 2.6 m | 48.6 / 52.4 deg | target lost |
| `blind_corner` s1, attempt 2 | 12.2 s | `memory-track`, two boxes | 16 deg, no range | 47.0 / 51.7 deg | target lost |
| `blind_corner` s3, attempt 2 | 11.9 s | `edge`, one box | -2 deg, 6.7 m | 44.2 / 45.9 deg | target lost |
| `blind_corner` s2, attempt 3 | 13.2 s | `edge`, one box | -15 deg, 5.2 m | 53.1 / 49.6 deg | found again after 2.0 s, in view 0.875 |
| `zigzag` s4, attempt 1 | 13.55 s | `memory-track`, two boxes | 34 deg, no range | -35.5 / -35.4 deg | found again after 2.75 s, in view 0.849 |

The boxes were told apart by stepping the simulator through the recorded poses, which names the source of every box. The
five runs are in the app as `blind_corner_s0_arc_ci2`, `blind_corner_s1_arc_ci2`, `blind_corner_s3_arc_ci2`,
`blind_corner_s2_arc_ci3` and `zigzag_s4_arc_ci1`. The 3% is the simulator's setting, not a rate measured here.

## Round 14c fusion with `avoid_arc` (local)

Round 14c (f8ddbc0, from the T22 session) changes sync_fusion only: a single far camera box no longer latches the stop
while the target is being followed. "r14c + arc" is f8ddbc0 with the follow_stop of eac329d and `avoid_arc` on. **The table is the local runner, not CI; on CI it scored 110, 109 and 108 (see "CI twin").** On CI, round 14c alone scored 106, 107 and 108.

| Local runner | r13 | r13 + arc | r14c | r14c + arc |
| --- | --- | --- | --- | --- |
| Seeds 0-4, attempts 1, 2, 3 (of 110 each) | 104, 105, 105 | 109, 110, 108 | 104, 105, 106 | 110, 110, 109 |
| `blind_corner`, `zigzag`, `side_step`, `crossing`, `pass_by`, seeds 5-64 | 253/300 | 284/300 | 258/300 | 289/300 |
| `blind_corner` alone, seeds 5-64 | 16/60 | 48/60 | 19/60 | 51/60 |
| Followed somebody else for 1 s or longer (by distance, see below) | 1/630 | 1/630 | 1/630 | 2/630 |
| Contacts | 0 | 0 | 0 | 0 |

- On top of `avoid_arc`, round 14c fixed 5 runs of the 300 and broke none (sign test p = 0.06), and 2 of 330 on seeds 0-4.
  Most of the gain is the arc: 36 fixed against 5 broken on round 13.
- Of the 11 runs r14c + arc still failed on seeds 5-64, 5 stopped on false camera boxes that round 14c does not wait
  for (two boxes in a row, or one whose range is close to the track's), 5 followed to the end with an in-view share of
  0.893-0.897, and one followed the bystander (below).

### Following somebody else

`tune.py` matched published targets to people by image column only, so a LiDAR track on somebody outside the image was
never counted. In `blind_corner` s50 with r14c + arc it reported 0 while the robot turned towards the bystander for 4.2 s.
It now also counts "wrong-range": the distance being followed is more than 0.3 m off the target's for 0.5 s or longer.
In a normal run they agree within 0.1 m in 99% of the commands.

| Run | Version | How long | What happened |
| --- | --- | --- | --- |
| `blind_corner` s40 | r13, r14c | 3.1 s | after the target left the image the LiDAR follow went to the bystander 0.6 m away; the robot backed off and turned 55 degrees towards them |
| `blind_corner` s1, attempt 3 | r13 + arc, r14c + arc | 4.3 s | the same |
| `blind_corner` s50 | r14c + arc | 4.2 s | the same; with r13 + arc a false camera box stopped the robot first |

All three lost the target. **This happens in every version, also round 13 without the arc**, about once in 300 runs.
The other wrong-range runs were 0.5-0.8 s, mostly in `crossing` and `pass_by` while a person walked between the robot
and the target. The one traced (`crossing` s52) backed away from the person for 0.2 s and then stood still until the
target came back; the rest were not traced.

## Why the robot lost the target

The bystander stands 0.55 m from the robot's straight path, so their near side is 5 cm outside the 0.30 m corridor.
Scan noise is about 3 cm per ray and the nearest ray counts, so on many scans they are inside it. The obstacle stop
holds the robot beside them. It then turns in place towards the target, which puts the bystander between the two
of them, and the target messages stop.

## Parameters alone do not fix it

120 random sets of the controller's own parameters (steering, gains, avoid timing) were tried, with every safety
setting left alone. The best passed 13/20 against 3/20. On new seeds the same set passed 6/20 against 8/20 for the
untouched code: it had been picked by luck. The ten best sets passed 5-10 of 20 there. The earlier trail mode
(`avoid_trail`) passed 2/40 on this code.

## The change

When the obstacle stop is about to brake on the follower's own arc, the robot takes the nearest clear arc instead,
if there is one. It
- is never faster than the follower asks, and bends at most 2/m;
- does not turn away from a target 20 degrees or more to one side;
- passes through the same obstacle stop, spin check and per-scan re-check as every other command;
- does nothing without a target message or a fresh scan.

`spin_clear_radius_m` 0.40, `obstacle_stop`, `obstacle_stop_m`, `max_decel`, `avoid_trail` off and the 0.90
in-view rule are unchanged. `scripts/check.py` passes (327 tests, 8 of them new; one checks 3000 random scenes
against the stop, the spin check and the speed limit).

An earlier version swerved whenever somebody was near the path. In `walk_up_same` seeds 8 and 9 it then followed the
stranger in the same clothes for 12 and 18 s. It now acts only when the stop would brake. `tune.py` counts runs
like that ("wrong-person") since.

Sensitivity (80 runs each, seeds 0-19, the same trigger before a last fix to slowed arcs): margin 0.02-0.04 m passed
54-61, 0.06 m passed 48-49, round 13 passed 23. The look-ahead made little difference.

## What it costs, and what is left

- **The robot passes walking people closer.** Centre to centre, median of the closest approach: `crossing` 0.61-0.62 m
  to 0.56 m, `shade_crossing` 0.62 m to 0.56-0.57 m; lowest 0.52 m. The body is 0.235 m to the side and a person is
  0.2 m in the simulator, so 0.52 m leaves about 9 cm. This is inside the stop's own 0.30 m corridor rule, but it is
  less than before.
- **About one `blind_corner` run in five still fails.** Of 18 lost runs classified, 17 stopped on a T22 conflict guard,
  14 of them because of a camera box on the other side of the image while the target was out of view. The T22
  report describes the same latch. That is a deliberate stop, so it was left alone.
- **The robot turns away from the target for a moment in `pass_by`**, in 19 of 25 runs (round 13: 5), for 0.3-0.4 s. Each
  time it was on an arc around the passer-by, who was 0.7 m away on the left, with the target 10-23 degrees to the left. The
  20 degree limit works on the published bearing, which lags the true one. The target never left the view (26 degrees at
  most, edge 35), and all runs passed. In `blind_corner` the turns away that round 13 had in 3 runs are gone.
- **`side_step` may get slightly worse.** Seeds 5-244, 3 attempts: 24 of 720 runs lost on round 13, 32 with `avoid_arc` (6 runs
  better, 14 worse; sign test p = 0.12, so not certain). In the two worse runs that were traced, the false far camera box of
  T22 latched the stop while the robot was on a slightly different path, and the camera did not see the target again. On
  round 14 fusion, which handles that box, it is 4 against 6 lost. See `round14.md`.
- **Passing runs have little margin**: the median in-view share is 0.91 against the 0.90 rule.

## T22 replay gate (E6)

The T22 replay of the recorded E6 session (`round13/replay5.py`, unmodified) with `avoid_arc` on: **0 wrong turns in 2520 runs**,
the same six cases x 420 timings as the round 13 reference. The option was really in use: it took an arc in 2478 of them, at
about 586 s. Every run has the same number of target messages and commands as its reference run.

The replay feeds recorded sensor data, so it shows what the controller commands, not where the robot would have gone. It ran
on the round 13 fusion code, not round 14.

## Before this goes on the robot

Review of the controller change, and a decision on the smaller distance to walking people. Motion is
still blocked.

## Files

`corner_arc/grid_*.json` are the settings, `corner_arc/rows_*.json` one row per run. `grid_r14c.json` reads round 14c from
`.cache/r14c` and `.cache/r14carc`, made with `git archive f8ddbc0 sim ros2_yolo_ws/scripts`; the second also gets
`ros2_yolo_ws/scripts/MAIN/Control/follow_stop_node.py` from eac329d. Re-run (the `arc` version must be
listed in `code_versions.json` or `code_versions.local.json` with commit eac329d):

```
python runner/tune.py --scenarios all --seeds 0-4 --attempts 1-5 --grid validation/corner_arc/grid_final.json
```

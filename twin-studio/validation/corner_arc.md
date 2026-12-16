# `blind_corner`: tuning, and a controller change that fixes most of it

2026-12-17. Simulation only: the local runner (`runner/local_twin.py`), not the CI twin and not the robot.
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
Round 13 on the CI twin scored 108/110 in one attempt (T22 report, run 49866847972), so it can meet the bar
without this change; the local runner puts it at 104-107. The change has not been run on CI.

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

CI twin, review of the controller change, and a decision on the smaller distance to walking people. Motion is
still blocked.

## Files

`corner_arc/grid_*.json` are the settings, `corner_arc/rows_*.json` one row per run. Re-run (the `arc` version must be
listed in `code_versions.json` or `code_versions.local.json` with commit eac329d):

```
python runner/tune.py --scenarios all --seeds 0-4 --attempts 1-5 --grid validation/corner_arc/grid_final.json
```

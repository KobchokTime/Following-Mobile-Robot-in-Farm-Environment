#!/usr/bin/env python3
"""Run many settings over many seeds in parallel and count passes. Simulation only.

    python runner/tune.py --scenarios blind_corner --seeds 0-9 --attempts 1-2 \
        --grid validation/corner_arc/grid_one_at_a_time.json --out rows.json

--grid is a JSON file {"name": {"code": "r13", "params": {"follow_stop": {"steer_mode": "bearing"}}}, ...};
without it only the baseline (--code, no overrides) runs. Runs are written to a temporary folder unless
--keep is given; --out keeps one row per run. A setting is compared with the first one run by run: the same
scenario, seed and attempt give every setting the same people, noise and message timing.
"lost": the target ended more than 2 m away. "wrong-person": somebody else was published as the target for 1 s
or longer without a break. The simulator matches a published target to a person by image column only, so this misses
a LiDAR track on something else outside the image or in the same direction. "wrong-range" finds those: for 0.5 s or
longer the robot followed something more than 0.3 m nearer or farther than the target. "turned-away": the robot was told
to turn away from the target.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import code_store

HERE = Path(__file__).resolve().parent
KEEP = ("final_gap_m", "min_person_range_m", "min_other_range_m", "target_visible_share", "target_in_camera_fov_end", "contact",
        "max_abs_target_bearing_deg", "published", "published_other")


MOVE = re.compile(r"\[(\d+\.\d+)\] \[follow_stop_node\]: \[MOVE\] dist=(-?[\d.]+)m")
BODY_M = 0.25  # the controller's distance is to the near side of the target, range_m is to their centre


def numbers(text: str) -> list[int]:
    """"0-4,8" -> [0, 1, 2, 3, 4, 8]"""
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def wrong_person_s(state: Path) -> float:
    """Longest time in a row that every published target was somebody else (the simulator knows whose box it was)."""
    worst, since = 0.0, None
    for line in state.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if not r["synced"]:
            continue
        if any(r["people"].get(n, {}).get("is_target", True) for n in r["synced"]):  # "?" is not somebody else
            since = None
        else:
            since = r["t"] if since is None else since
            worst = max(worst, r["t"] - since)
    return round(worst, 2)


def wrong_range_s(run: Path) -> float:
    """Longest time in a row that the distance being followed was more than 0.3 m off the target's true one.

    In a normal run the two agree within 0.1 m (99% of the commands), also while the LiDAR follows alone.
    """
    offset = json.loads((run / "run.json").read_text(encoding="utf-8"))["log_offset_s"]
    states = [json.loads(line) for line in (run / "state.jsonl").read_text(encoding="utf-8").splitlines()]
    worst, since, last = 0.0, None, None
    for m in MOVE.finditer((run / "follow_stop.log").read_text(encoding="utf-8")):
        t = float(m[1]) - offset
        people = states[min(len(states) - 1, max(0, round(t * 10) - 1))]["people"].values()  # 10 states a second
        target = next(p["range_m"] for p in people if p["is_target"])
        if abs(target - BODY_M - float(m[2])) <= 0.3:
            since = None
            continue
        if since is None or t - last > 0.5:
            since = t
        last = t
        worst = max(worst, t - since)
    return round(worst, 2)


def turned_away_s(state: Path) -> float:
    """Total time the command turned away from the target's true bearing (T22 round 14, wrongway.py: at least 0.2 rad/s,
    target at least 10 degrees off centre, for 0.3 s or longer without a break)."""
    total, spell = 0, 0
    for line in [*state.read_text(encoding="utf-8").splitlines(), None]:
        away = False
        if line:
            r = json.loads(line)
            w = r["cmd"]["angular_z"]
            b = next(p["bearing_deg"] for p in r["people"].values() if p["is_target"])
            away = abs(b) >= 10 and abs(w) >= 0.2 and b * w < 0
        if away:
            spell += 1
        else:
            total += spell if spell >= 3 else 0  # 10 states a second
            spell = 0
    return round(total / 10, 1)


def one(job, root: Path) -> dict:
    name, setting, scenario, seed, attempt = job
    out = root / f"{name}_{scenario}_s{seed}_a{attempt}"
    cmd = [sys.executable, str(HERE / "local_twin.py"), "run", "--code", setting["code"], "--scenario", scenario,
           "--seed", str(seed), "--attempt", str(attempt), "--out", str(out)]
    if setting.get("params"):
        cmd += ["--params", json.dumps(setting["params"])]
    done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          env={**os.environ, "PYTHONUTF8": "1"})
    if done.returncode:
        raise RuntimeError(f"{name} {scenario} s{seed} a{attempt}: {done.stderr[-800:]}")
    r = json.loads(done.stdout.splitlines()[-1])["result"]
    return {"setting": name, "scenario": scenario, "seed": seed, "attempt": attempt, "passed": r["passed"],
            "wrong_person_s": wrong_person_s(out / "state.jsonl"), "wrong_range_s": wrong_range_s(out),
            "turned_away_s": turned_away_s(out / "state.jsonl"),
            **{k: r[k] for k in KEEP if k in r}}


def wilson(k: int, n: int) -> tuple[float, float]:
    z, p = 1.96, k / n
    mid, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (mid - half) / (1 + z * z / n), (mid + half) / (1 + z * z / n)


def summary(rows: list[dict], names: list[str]) -> list[str]:
    by = {n: {(r["scenario"], r["seed"], r["attempt"]): r for r in rows if r["setting"] == n} for n in names}
    base = by[names[0]]
    width = max(map(len, names))
    out = [f"{'setting':{width}}  passed      95% CI       lost  contacts  wrong-person  wrong-range  turned-away  gained/broken"]
    for n in names:
        rs = by[n]
        k = sum(r["passed"] for r in rs.values())
        lo, hi = wilson(k, len(rs))
        gained = sum(r["passed"] and not base[key]["passed"] for key, r in rs.items())
        broken = sum(not r["passed"] and base[key]["passed"] for key, r in rs.items())
        out.append(f"{n:{width}}  {k:4d}/{len(rs):<4d}  {lo:4.0%}-{hi:4.0%}  {sum(r['final_gap_m'] > 2 for r in rs.values()):5d}"
                   f"  {sum(r['contact'] for r in rs.values()):8d}  {sum(r['wrong_person_s'] >= 1.0 for r in rs.values()):12d}"
                   f"  {sum(r['wrong_range_s'] >= 0.5 for r in rs.values()):11d}"
                   f"  {sum(r['turned_away_s'] > 0 for r in rs.values()):11d}  +{gained}/-{broken}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--code", default="r13")
    ap.add_argument("--scenarios", default="blind_corner", help="comma separated, or 'all'")
    ap.add_argument("--seeds", type=numbers, default=numbers("0-4"))
    ap.add_argument("--attempts", type=numbers, default=numbers("1"))
    ap.add_argument("--grid", type=Path)
    ap.add_argument("--only", help="comma separated setting names from --grid (the first is the reference)")
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--keep", type=Path, help="keep every run's files here")
    args = ap.parse_args()
    grid = json.loads(args.grid.read_text(encoding="utf-8")) if args.grid else {"baseline": {}}
    names = args.only.split(",") if args.only else list(grid)
    settings = {n: {"code": args.code, **grid[n]} for n in names}
    for c in {s["code"] for s in settings.values()}:
        code_store.export(c)
    if args.scenarios == "all":
        done = subprocess.run([sys.executable, str(HERE / "local_twin.py"), "describe", "--code", "r13"],
                              capture_output=True, text=True, encoding="utf-8", check=True)
        scenarios = [s["name"] for s in json.loads(done.stdout.splitlines()[-1])["scenarios"]]
    else:
        scenarios = args.scenarios.split(",")
    jobs = [(n, settings[n], sc, sd, a) for sc in scenarios for sd in args.seeds for a in args.attempts for n in names]
    started = time.time()
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(lambda j: one(j, args.keep or Path(tmp)), jobs))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        head = {"settings": settings, "scenarios": scenarios, "seeds": args.seeds, "attempts": args.attempts}
        args.out.write_text(json.dumps(head)[:-1] + ', "rows": [\n' + ",\n".join(map(json.dumps, rows)) + "\n]}\n",
                            encoding="utf-8")
    print("\n".join(summary(rows, names)))
    if len(scenarios) > 1:
        print(f"\n{'passed per scenario':24}" + "".join(f"{n:>12}" for n in names))
        for sc in scenarios:
            part = [[r["passed"] for r in rows if r["scenario"] == sc and r["setting"] == n] for n in names]
            print(f"{sc:24}" + "".join(f"{sum(p):>8}/{len(p):<3}" for p in part))
    print(f"{len(rows)} runs in {time.time() - started:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

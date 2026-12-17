#!/usr/bin/env python3
"""Import recorded CI twin runs into data/recorded/, and work out what the recording leaves out.

    python runner/import_recorded.py                  # the runs listed in recorded_sources.json
    python runner/import_recorded.py --dir RUN_DIR --id my_run   # any folder with state.jsonl and score.json

The original files are copied byte for byte and checked against MD5SUMS.txt; if the source has none, one is written
at import. Two things are derived:

sensors.json  state.jsonl has no LiDAR points or camera boxes. The simulator draws all its noise from
              seeded streams, so stepping the same world code through the recorded poses gives them again.
              The wheel slip is drawn from the same stream as the LiDAR noise and *is* visible in the
              recorded speeds, so comparing it at every moving step proves the streams are in step. If
              they are not, no sensors.json is written.
log_offset_s  Log lines have wall-clock stamps and states have simulated time. The offset is found by
              matching the commands the controller logged to the commands the world received.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

import code_store
from local_twin import pack_scan, passed, scene_of

STUDIO = code_store.STUDIO
LOGS = ("sync_fusion", "follow_stop", "fusion_prob", "lidar_sectorizer", "world")
LINE = re.compile(r"^\[(\w+)\] \[(\d+)\.(\d+)\] \[([^\]]+)\]: (.*)$")
MOVE = re.compile(r"v=\((-?[\d.]+), (-?[\d.]+)\)")
TICKS = 5  # 50 Hz physics, 10 Hz sensors (world_node.py)


def align_logs(rows: list[dict], log_text: str) -> dict:
    """Offset between log stamps and simulated time, from matching commands; residuals say how good it is."""
    sent = []  # (simulated arrival time, linear, angular) of each command the world received
    for r in rows:
        c = r["cmd"]
        if c["age_s"] is None:
            continue
        t = round(r["t"] - c["age_s"], 3)
        if not sent or t > sent[-1][0] + 1e-6:
            sent.append((t, c["linear_x"], c["angular_z"]))
    logged = []
    for line in log_text.splitlines():
        m, v = LINE.match(line), MOVE.search(line)
        if m and v:
            logged.append((int(m[2]) + int(m[3]) / 1e9, float(v[1]), float(v[2])))
    # the line rounds to two decimals; only commands that move say anything about timing
    pairs = [(lt - st) for lt, lv, lw in logged for st, sv, sw in sent
             if (abs(sv) > 0.02 or abs(sw) > 0.02) and abs(lv - sv) <= 0.0051 and abs(lw - sw) <= 0.0051]
    if len(pairs) < 10:
        raise SystemExit("not enough matching commands to align the logs")
    centre = Counter(round(p / 0.05) for p in pairs).most_common(1)[0][0] * 0.05
    close = [p for p in pairs if abs(p - centre) <= 0.06]
    offset = statistics.median(close)
    return {"log_offset_s": round(offset, 4), "matched_commands": len(close), "logged_commands": len(logged),
            "residual_p95_s": round(sorted(abs(p - offset) for p in close)[int(0.95 * (len(close) - 1))], 4)}


def rebuild_sensors(rows: list[dict], score: dict, code: Path):
    """The scans and boxes of a recorded run, and the evidence that they are the same ones."""
    sys.path.insert(0, str(code))
    sys.dont_write_bytecode = True
    scenarios, world_mod = importlib.import_module("sim.twin.scenarios"), importlib.import_module("sim.twin.world")
    world = scenarios.build(score["scenario"], seed=score["seed"], bridge_mode=score["bridge_mode"],
                            realism=world_mod.Realism() if score["realism"] else None)
    frames, worst, checked = [], 0.0, 0
    for r in rows:
        slip = (0.0, 0.0)
        for _ in range(TICKS):
            world.t += 0.02
            if world.realism:
                slip = tuple(world.real_rng.gauss(0.0, world.realism.wheel_slip) for _ in "lr")
        rec = r["robot"]
        if abs(round(world.t, 3) - r["t"]) > 1e-9:
            raise SystemExit(f"state.jsonl skips a sensor step at t={r['t']}")
        world.x, world.y, world.yaw = rec["x"], rec["y"], math.radians(rec["yaw_deg"])
        v, w = world_mod.wheel_twist(world.robot, rec["rpm_left"] * (1 + slip[0]), rec["rpm_right"] * (1 + slip[1]))
        if rec["rpm_left"] or rec["rpm_right"]:
            checked += 1
            worst = max(worst, abs(v - rec["v"]), abs(w - rec["w"]))
        ranges = world.scan()
        boxes = [list(d.box) for d in world.detections()]
        for name, p in world.state()["people"].items():  # the scripted people are where the recording says
            worst_p = abs(p["range_m"] - r["people"][name]["range_m"])
            if worst_p > 1e-6:
                raise SystemExit(f"{name} is {worst_p:.3f} m off at t={r['t']}: not the same scenario code")
        frames.append({"t": r["t"], "scan": pack_scan(ranges), "boxes": boxes})
    proof = {"moving_steps_checked": checked, "max_speed_difference": worst, "same_stream": checked > 0 and worst < 1e-9}
    return world, frames, proof


def params_of(score: dict) -> dict:
    """score.json keeps overrides as "node.name:=value"; a bare "name:=value" went to every node and is kept under "*"."""
    out: dict = {}
    for item in score.get("ros_params") or []:
        key, _, text = item.partition(":=")
        node, name = key.split(".", 1) if "." in key else ("*", key)
        try:
            value = json.loads(text.lower() if text in ("True", "False") else text)
        except json.JSONDecodeError:
            value = text
        out.setdefault(node, {})[name] = value
    return out


def import_run(run_id: str, files: dict[str, bytes], code_id: str, origin: dict) -> None:
    out = STUDIO / "data" / "recorded" / run_id
    out.mkdir(parents=True, exist_ok=True)
    sums = {name.lstrip("*"): md5 for md5, name in
            (line.split() for line in files.get("MD5SUMS.txt", b"").decode().splitlines() if line.strip())}
    for name, blob in files.items():
        if name in sums and hashlib.md5(blob).hexdigest() != sums[name]:
            raise SystemExit(f"{run_id}/{name} does not match MD5SUMS.txt")
        (out / name).write_bytes(blob)
    if "MD5SUMS.txt" not in files:  # none came with the run: keep the sums of the files as they were copied
        (out / "MD5SUMS.txt").write_text("".join(f"{hashlib.md5(b).hexdigest()} *{n}\n" for n, b in sorted(files.items())),
                                         encoding="utf-8", newline="\n")
    rows = [json.loads(line) for line in files["state.jsonl"].decode().splitlines() if line.strip()]
    score = json.loads(files["score.json"])
    code, info = code_store.export(code_id)
    align = align_logs(rows, files["follow_stop.log"].decode("utf-8", "replace"))
    world, frames, proof = rebuild_sensors(rows, score, code)
    if proof["same_stream"]:
        (out / "sensors.json").write_text(json.dumps({
            "origin": "rebuilt", "note": "Not in the recording. Rebuilt by stepping the same simulator code and seed "
            "through the recorded poses; the noise stream was checked against the recorded wheel slip.",
            "proof": proof, "rays": world.sensors.lidar_rays, "frames": frames}, separators=(",", ":")), encoding="utf-8")
    else:
        (out / "sensors.json").unlink(missing_ok=True)
    spec = importlib.import_module("sim.twin.scenarios").SCENARIO_LOOKUP[score["scenario"]]
    (out / "run.json").write_text(json.dumps({
        "source": "recorded", "engine": "ros2-ci", "scenario": score["scenario"], "seed": score["seed"],
        "attempt": origin.get("attempt"), "bridge_mode": score["bridge_mode"], "realism": score["realism"],
        "params": params_of(score), "code": info, "origin": origin, "passed": passed(score), "alignment": align,
        "log_offset_s": align["log_offset_s"], "sensors_proof": proof, "scene": scene_of(world, spec)},
        indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{run_id}: {len(rows)} states, log offset matched on {align['matched_commands']} commands "
          f"(95% within {align['residual_p95_s'] * 1000:.0f} ms), sensors "
          f"{'rebuilt, max speed difference %.1e over %d steps' % (proof['max_speed_difference'], proof['moving_steps_checked']) if proof['same_stream'] else 'NOT rebuilt: ' + str(proof)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", type=Path, help="a folder with state.jsonl, score.json and the node logs")
    ap.add_argument("--id", help="name for --dir")
    ap.add_argument("--code", default=code_store.versions()["default"])
    ap.add_argument("--attempt", type=int)
    ap.add_argument("--workflow-run", type=int, help="GitHub Actions run the folder came from")
    args = ap.parse_args()
    if args.dir:
        names = ["state.jsonl", "score.json", "MD5SUMS.txt", *(f"{n}.log" for n in LOGS)]
        files = {n: (args.dir / n).read_bytes() for n in names if (args.dir / n).exists()}
        import_run(args.id or args.dir.name, files, args.code, {"folder": args.dir.name, "attempt": args.attempt,
                                                                   "workflow_run": args.workflow_run})
        return 0
    repo = STUDIO.parent
    for s in json.loads((STUDIO / "recorded_sources.json").read_text(encoding="utf-8"))["runs"]:
        commit = code_store._git(repo, "rev-parse", "--verify", s["ref"]).decode().strip()
        names = code_store._git(repo, "ls-tree", "--name-only", commit, s["path"] + "/").decode().split()
        files = {n.rsplit("/", 1)[1]: code_store._git(repo, "cat-file", "blob", f"{commit}:{n}") for n in names}
        import_run(s["id"], files, s["code"], {"commit": commit, "path": s["path"], "attempt": s["attempt"],
                                               "workflow_run": s["workflow_run"]})
    return 0


if __name__ == "__main__":
    sys.exit(main())

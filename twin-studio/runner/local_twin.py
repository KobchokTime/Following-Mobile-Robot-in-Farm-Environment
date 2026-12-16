#!/usr/bin/env python3
"""Run twin scenarios on this PC, without ROS 2 or Docker.

    python runner/local_twin.py describe [--code r12]
    python runner/local_twin.py run --scenario blind_corner --seed 1 --attempt 1 --out data/local/example

The world node, the LiDAR sectorizer, both fusion nodes and the controller are the project's own
files, read from git and loaded unmodified. Only `rclpy` is replaced (see rosless.py), so there is no
ROS network and no way to reach a robot. Output has the CI twin's format (state.jsonl, score.json, one
log per node) plus sensors.json (the LiDAR points and camera boxes that were published) and run.json.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib
import importlib.util
import json
import math
import random
import sys
import tempfile
import time
from pathlib import Path

import code_store
import rosless

PROGRAMS = {  # log name -> (script, class), in the order sim/twin/pipeline.py starts them
    "lidar_sectorizer": ("Lidar/lidar_sectorizer_node.py", "LidarSectorizer"),
    "sync_fusion": ("Image/sync_fusion_node.py", "SyncFusionNode"),
    "fusion_prob": ("Image/fusion_prob_node.py", "FusionProbNode"),
    "follow_stop": ("MAIN/Control/follow_stop_node.py", "FollowStopNode"),
}
START_NS = 1_797_072_968 * 10**9  # fixed, so a run depends only on its settings
ENGINE = "local-lockstep-1"


def passed(s: dict) -> bool:
    """The pass rule of experiments/sim/scripts/collect_runs.py."""
    return bool(s.get("target_in_camera_fov_end")) and s["final_gap_m"] <= 1.5 and not s["contact"] \
        and s.get("target_visible_share", 0) >= 0.9


def load_script(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_graph(code: Path, out: Path, overrides: dict, rng: random.Random):
    sim = rosless.Sim(START_NS, rng)
    graph = rosless.Graph(sim, out, overrides)
    rosless.install(graph)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(code))
    nodes = {}
    for program, (script, cls) in PROGRAMS.items():
        graph.current = program
        sim.now = START_NS + int(rng.uniform(0.0, 0.25) * 1e9)  # the programs never start together
        nodes[program] = getattr(load_script(code / code_store.SCRIPTS / script, f"twin_{program}"), cls)()
    return sim, graph, nodes


def describe(version_id: str) -> dict:
    """Scenarios and node parameters of one code version, read from the code itself."""
    code, info = code_store.export(version_id)
    with tempfile.TemporaryDirectory() as tmp:
        _, graph, nodes = build_graph(code, Path(tmp), {}, random.Random(0))
        for f in graph.files:
            f.close()
    scenarios = importlib.import_module("sim.twin.scenarios")
    return {
        "code": info,
        "scenarios": [{"name": n, "doc": s["doc"], "duration_s": s["duration_s"]}
                      for n, s in sorted(scenarios.SCENARIO_LOOKUP.items())],
        "params": {p: [{"name": k, "default": v, "type": type(v).__name__} for k, v in node._params.items()
                       if not k.endswith("_topic")] for p, node in nodes.items()},
    }


def scene_of(world, spec: dict) -> dict:
    """What the simulator's world contains, for drawing. Not part of state.jsonl."""
    s, r = world.sensors, world.robot
    return {
        "people": [{"name": p.name, "is_target": p.is_target, "clothing_cbcr": list(p.clothing),
                    "waypoints": [list(w) for w in p.waypoints],
                    "hidden": [list(h) for h in spec.get("hidden", {}).get(p.name, [])]} for p in world.people],
        "clutter": [list(c) for c in world.realism.clutter] if world.realism else [],
        "shade": [list(b) for b in spec.get("shade", [])],
        "blackouts": [list(b) for b in spec.get("blackouts", [])],
        "camera": {"hfov_deg": s.camera_hfov_deg, "width": s.image_width, "height": s.image_height,
                   "height_m": s.camera_height_m, "detect_range_m": list(s.detect_range_m)},
        "lidar": {"rays": s.lidar_rays, "range_max_m": s.lidar_range_max_m},
        "robot": {"wheel_radius_m": r.wheel_radius_m, "track_width_m": r.track_width_m},
        "person_radius_m": 0.2, "person_height_m": s.person_height_m, "duration_s": spec["duration_s"],
    }


def pack_scan(ranges) -> list:
    """Finite returns as a flat [ray index, range in mm, ...] list."""
    return [v for i, r in enumerate(ranges) if math.isfinite(r) for v in (i, round(r * 1000))]


def run(args) -> dict:
    code, info = code_store.export(args.code)
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    overrides = json.loads(args.params) if args.params else {}
    manifest = {"source": "local", "engine": ENGINE, "scenario": args.scenario, "seed": args.seed,
                "attempt": args.attempt, "bridge_mode": args.bridge_mode, "realism": not args.no_realism,
                "params": overrides, "code": info, "started": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    rng = random.Random(f"{args.scenario}/{args.seed}/{args.attempt}")
    sim, graph, nodes = build_graph(code, out, {
        **overrides,
        "world": {"scenario": args.scenario, "seed": args.seed, "bridge_mode": args.bridge_mode,
                  "log_path": str(out / "state.jsonl"), "realism": not args.no_realism}}, rng)
    for program, values in overrides.items():
        unknown = set(values) - set(nodes[program]._params)
        if unknown:
            raise SystemExit(f"{program} does not declare: {', '.join(sorted(unknown))}")

    started = time.time()
    frames = []
    with contextlib.redirect_stdout(sys.stderr):
        world_node = importlib.import_module("sim.twin.world_node")
        holder = {}

        def start_world():
            graph.current = "world"
            holder["node"] = world_node.TwinWorldNode()

        def on_scan(_, msg):
            frames.append({"scan": pack_scan(msg.ranges), "boxes": []})

        def on_frame(_, msg):
            d = list(msg.data)
            frames[-1]["boxes"] = [d[5 + 7 * i:9 + 7 * i] for i in range(d[4])]

        def on_state(_, msg):
            frames[-1]["t"] = json.loads(msg.data)["t"]
            frames[-1]["wall"] = round((sim.now - START_NS) / 1e9, 4)
            if args.progress and len(frames) % 20 == 0:
                print(json.dumps({"progress": frames[-1]["t"] / holder["node"].spec["duration_s"]}),
                      file=sys.__stdout__, flush=True)

        graph.taps = {"/scan": [on_scan], "/yolo_frame": [on_frame], "/sim/state": [on_state]}
        # run_scenario.py waits 2.0 s before it starts the world, which takes about 0.6 s to come up
        sim.at(START_NS + int(rng.uniform(2.5, 2.8) * 1e9), start_world)
        sim.run(lambda: "node" in holder and holder["node"].done)
    graph.stopped = True
    holder["node"].close()
    for f in graph.files:
        f.close()

    score_mod = importlib.import_module("sim.twin.score")
    spec = holder["node"].spec
    score = {"scenario": args.scenario, "bridge_mode": args.bridge_mode, "seed": args.seed,
             "ros_params": [f"{p}.{k}:={v}" for p, kv in overrides.items() for k, v in kv.items()],
             "realism": not args.no_realism, "doc": spec["doc"], **score_mod.score(score_mod.load(out / "state.jsonl"))}
    (out / "score.json").write_text(json.dumps(score, indent=2) + "\n", encoding="utf-8")
    sensors = {"origin": "published", "note": "The scan and boxes the simulated sensors published in this run.",
               "rays": holder["node"].world.sensors.lidar_rays, "frames": frames}
    (out / "sensors.json").write_text(json.dumps(sensors, separators=(",", ":")), encoding="utf-8")
    manifest.update(scene=scene_of(holder["node"].world, spec), passed=passed(score),
                    # log time = simulated time + this
                    log_offset_s=START_NS / 1e9 + frames[0]["wall"] - frames[0]["t"],
                    compute_s=round(time.time() - started, 2))
    (out / "run.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"passed": manifest["passed"], **score}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("describe", help="print scenarios and node parameters as JSON")
    d.add_argument("--code", default=code_store.versions()["default"])
    r = sub.add_parser("run", help="run one scenario")
    r.add_argument("--code", default=code_store.versions()["default"])
    r.add_argument("--scenario", required=True)
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--attempt", type=int, default=1, help="message-timing seed: the same number repeats the run exactly")
    r.add_argument("--bridge-mode", default="mps", choices=["current", "fixed", "diff_drive", "mps"])
    r.add_argument("--no-realism", action="store_true")
    r.add_argument("--params", help='JSON, e.g. {"sync_fusion": {"lidar_out_of_view_max_s": 3.0}}')
    r.add_argument("--out", required=True)
    r.add_argument("--progress", action="store_true", help="print progress lines for the app")
    args = ap.parse_args()
    if args.cmd == "describe":
        print(json.dumps(describe(args.code)))
    else:
        print(json.dumps({"result": run(args)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

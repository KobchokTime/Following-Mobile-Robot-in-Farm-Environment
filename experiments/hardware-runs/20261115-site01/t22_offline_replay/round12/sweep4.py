"""(sweep4: sweep3 plus the replay4 out-of-view totals. sweep3: sweep2 plus bag md5, params, the log kinds and the sweep script md5.)
420-timing E6 sweep with replay3 (optional drop window). Writes a summary JSON with per-run wrong turns,
[CONFLICT] on counts, synced counts and md5s. Usage: sweep3.py PY HARNESS BAG CODE OUT [harness args ...]
(e.g. --drop 587.20 587.80 or --drop 587.38 587.80 --inject 587.85 460)"""
import hashlib, json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
py, harness, bag, code, out = sys.argv[1:6]
extra = sys.argv[6:]
out = Path(out); out.mkdir(parents=True, exist_ok=True)
D = list(range(0, 101, 5)); P = list(range(0, 100, 5))
def run(j):
    d, p = j
    f = out / f"d{d}_p{p}.json"
    cmd = [py, "-I", harness, bag, "--code", code, "--preset", "e6", "--yolo-delay-ms", str(d),
           "--timer-phase-ms", str(p), "--out", str(f)] + extra
    subprocess.run(cmd, check=True, capture_output=True)
    r = json.loads(f.read_text(encoding="utf-8"))
    return {"d": d, "p": p, "wrong": len(r["replayed"]["wrong_direction"]),
            "wrong_t": [w["t"] for w in r["replayed"]["wrong_direction"]][:3],
            "synced": r["replayed"]["synced"], "cmd_vel": r["replayed"]["cmd_vel"],
            "conflict_on": len(r.get("conflict_on", [])), "conflict_lines": r.get("conflict_lines"), "log_kinds": r.get("log_kinds"),
            "md5": r.get("md5"), "params": r.get("params"),
            "blind_turns": r["replayed"].get("blind_turns"), "blind_turn_max_gap_s": r["replayed"].get("blind_turn_max_gap_s"),
            "edge_synced": r["replayed"].get("edge_synced")}
with ThreadPoolExecutor(8) as ex:
    rows = list(ex.map(run, [(d, p) for d in D for p in P]))
summ = {"bag": Path(bag).name, "code": code, "args": extra, "runs": len(rows),
        "wrong_runs": sum(1 for r in rows if r["wrong"]), "runs_with_conflict": sum(1 for r in rows if r["conflict_on"]),
        "synced_total": sum(r["synced"] for r in rows), "md5": rows[0]["md5"],
        "blind_turns_total": sum(r["blind_turns"] or 0 for r in rows), "edge_synced_total": sum(r["edge_synced"] or 0 for r in rows),
        "blind_turn_max_gap_s": max(r["blind_turn_max_gap_s"] or 0 for r in rows),
        "md5_consistent": all(r["md5"] == rows[0]["md5"] for r in rows),
        "bag_md5": hashlib.md5(Path(bag).read_bytes()).hexdigest() if Path(bag).is_file() else
                   {f.name: hashlib.md5(f.read_bytes()).hexdigest() for f in sorted(Path(bag).iterdir()) if f.is_file()},
        "sweep_md5": hashlib.md5(Path(__file__).read_bytes()).hexdigest(), "params": rows[0]["params"],
        "log_kind_runs": {k: sum(1 for r in rows if (r["log_kinds"] or {}).get(k)) for k in (rows[0]["log_kinds"] or {})},
        "rows": rows}
(out.parent / f"{out.name}.json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
print(out.name, summ["runs"], "runs,", summ["wrong_runs"], "wrong,", summ["runs_with_conflict"], "with [CONFLICT] on, synced", summ["synced_total"], "blind turns", summ["blind_turns_total"], "edge synced", summ["edge_synced_total"], "max gap", summ["blind_turn_max_gap_s"])
for r in rows:
    if r["wrong"]: print("  wrong", r["d"], r["p"], r["wrong_t"])

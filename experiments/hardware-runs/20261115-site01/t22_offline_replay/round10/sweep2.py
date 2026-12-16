"""420-timing E6 sweep with replay_drop2 (optional drop window). Writes a summary JSON with per-run wrong turns,
[CONFLICT] on counts, synced counts and md5s. Usage: sweep2.py PY HARNESS BAG CODE OUT [harness args ...]
(e.g. --drop 587.20 587.80 or --drop 587.38 587.80 --inject 587.85 460)"""
import json, subprocess, sys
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
            "conflict_on": len(r.get("conflict_on", [])), "conflict_lines": r.get("conflict_lines"), "md5": r.get("md5")}
with ThreadPoolExecutor(8) as ex:
    rows = list(ex.map(run, [(d, p) for d in D for p in P]))
summ = {"bag": Path(bag).name, "code": code, "args": extra, "runs": len(rows),
        "wrong_runs": sum(1 for r in rows if r["wrong"]), "runs_with_conflict": sum(1 for r in rows if r["conflict_on"]),
        "synced_total": sum(r["synced"] for r in rows), "md5": rows[0]["md5"], "rows": rows}
(out.parent / f"{out.name}.json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
print(out.name, summ["runs"], "runs,", summ["wrong_runs"], "wrong,", summ["runs_with_conflict"], "with [CONFLICT] on, synced", summ["synced_total"])
for r in rows:
    if r["wrong"]: print("  wrong", r["d"], r["p"], r["wrong_t"])

"""Audit r11: pick runs from stamped sweep JSONs and run instr_replay.py on them (8 threads).
Usage: instr_batch.py PY REPLAY3 BAG CODE OUTDIR"""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
py, replay, bag, code, out = sys.argv[1:6]
here = Path(__file__).resolve().parent; root = here.parent
out = Path(out); out.mkdir(parents=True, exist_ok=True)
CASES = {"nodrop": [], "drop1": ["--drop", "587.70", "587.80"], "drop2": ["--drop", "587.55", "587.80"],
         "drop3": ["--drop", "587.38", "587.80"], "drop4": ["--drop", "587.20", "587.80"],
         "inject": ["--drop", "587.38", "587.80", "--inject", "587.85", "460"]}
SRC11 = {"nodrop": "round11/sweep_r11_nodrop.json", "drop1": "round11/sweep_r11_drop1.json", "drop3": "round11/sweep_r11_drop3.json",
         "drop4": "round11/sweep_r11_drop4.json", "inject": "round11/sweep_r11_drop3_inject460.json"}
SRC11B = {"nodrop": "round11b/sweep_r11b_nodrop.json", "drop1": "round11b/sweep_r11b_drop1.json", "drop2": "round11b/sweep_r11b_drop2.json",
          "drop3": "round11b/sweep_r11b_drop3.json", "drop4": "round11b/sweep_r11b_drop4.json", "inject": "round11b/sweep_r11b_drop3_inject460.json"}
jobs = set()
for case, f in SRC11.items():   # runs where the round-11 assist-step guard refused something
    for r in json.load(open(root / f))["rows"]:
        if (r["log_kinds"] or {}).get("[CONFLICT] assist-jump"):
            jobs.add((case, r["d"], r["p"]))
for case, f in SRC11B.items():  # runs that entered covered mode at 1cf69aa
    for r in json.load(open(root / f))["rows"]:
        if (r["log_kinds"] or {}).get("[COVER] on"):
            jobs.add((case, r["d"], r["p"]))
jobs = sorted(jobs)
print(len(jobs), "runs")
def run(j):
    case, d, p = j
    o = out / f"{case}_d{d}_p{p}.json"
    if not o.exists():
        subprocess.run([py, "-I", str(here / "instr_replay.py"), replay, str(o), bag, "--code", code, "--preset", "e6",
                        "--yolo-delay-ms", str(d), "--timer-phase-ms", str(p), "--out", str(out / f"{case}_d{d}_p{p}.res.json")]
                       + CASES[case], check=True, capture_output=True)
    return j
with ThreadPoolExecutor(8) as ex:
    list(ex.map(run, jobs))
json.dump(jobs, open(out / "_jobs.json", "w"))

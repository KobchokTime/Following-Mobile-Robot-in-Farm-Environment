import json, subprocess, sys, itertools
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
py, harness, bag, code, out = sys.argv[1:6]
out = Path(out); out.mkdir(parents=True, exist_ok=True)
DROPS = {"none": None, "drop1": (587.70, 587.80), "drop2": (587.55, 587.80)}
INJ = [587.75, 587.85, 587.95]
CX = [int(a) for a in sys.argv[6].split(",")] if len(sys.argv) > 6 else [280]
D = [0, 20, 40, 60, 80, 100]; P = [0, 25, 50, 75]
def run(j):
    dn, ti, cx, d, p = j
    f = out / f"{dn}_{ti}_{cx}_d{d}_p{p}.json"
    cmd = [py, "-I", harness, bag, "--code", code, "--preset", "e6", "--yolo-delay-ms", str(d),
           "--timer-phase-ms", str(p), "--out", str(f), "--inject", str(ti), str(cx)]
    if DROPS[dn]: cmd += ["--drop", str(DROPS[dn][0]), str(DROPS[dn][1])]
    subprocess.run(cmd, check=True, capture_output=True)
    r = json.loads(f.read_text(encoding="utf-8"))
    return j, r["replayed"]["wrong_direction"], [l for l in r["sync_fusion_log_tail"] if "CONFLICT" in l]
jobs = list(itertools.product(DROPS, INJ, CX, D, P))
with ThreadPoolExecutor(8) as ex:
    res = list(ex.map(run, jobs))
from collections import Counter
c = Counter((j[0], j[1], j[2]) for j, w, _ in res if w)
print(len(res), "runs;", sum(1 for _, w, _ in res if w), "with wrong turn")
for k in itertools.product(DROPS, INJ, CX): print(k, c.get(k, 0), "/", len(D) * len(P))
for j, w, l in res:
    if w: print(j, [x["t"] for x in w][:5], l[-2:])

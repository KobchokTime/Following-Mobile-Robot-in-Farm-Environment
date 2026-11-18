"""420-timing E6 sweep with a centroid drop window: sweep_drop.py PY HARNESS BAG CODE OUT A B"""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
py, harness, bag, code, out, a, b = sys.argv[1:8]
out = Path(out); out.mkdir(parents=True, exist_ok=True)
D = list(range(0, 101, 5)); P = list(range(0, 100, 5))
def run(j):
    d, p = j
    f = out / f"d{d}_p{p}.json"
    subprocess.run([py, "-I", harness, bag, "--code", code, "--preset", "e6", "--yolo-delay-ms", str(d),
                    "--timer-phase-ms", str(p), "--drop", a, b, "--out", str(f)], check=True, capture_output=True)
    r = json.loads(f.read_text(encoding="utf-8"))["replayed"]
    return d, p, r
with ThreadPoolExecutor(8) as ex:
    res = list(ex.map(run, [(d, p) for d in D for p in P]))
bad = [(d, p, [w["t"] for w in r["wrong_direction"]][:3]) for d, p, r in res if r["wrong_direction"]]
print(out.name, len(res), "runs,", len(bad), "with wrong turn; synced total", sum(r["synced"] for _, _, r in res))
for x in bad: print(" ", x)

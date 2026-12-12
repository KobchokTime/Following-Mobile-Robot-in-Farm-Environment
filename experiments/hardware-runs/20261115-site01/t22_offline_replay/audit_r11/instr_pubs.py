"""Audit r11: out-of-view LiDAR publishes after big assist steps (instr2 outputs). Usage: instr_pubs.py INSTR_DIR"""
import glob, json, os, sys
from collections import defaultdict
agg = defaultdict(lambda: defaultdict(int)); ex = {}
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.json"))):
    if f.endswith((".res.json", "_jobs.json")):
        continue
    name = os.path.basename(f)[:-5]; case = name.split("_d")[0]
    r = json.load(open(f))
    if not r["assist_big"]:
        continue
    a = agg[case]; a["runs"] += 1
    t_big = min(x[0] for x in r["assist_big"])
    after = [p for p in r["track_pubs"] if p[0] >= t_big - 1e-6]
    a["pubs_after_first_big_step"] += len(after)
    a["assisted_pubs_after"] += sum(p[1] for p in after)
    a["assisted_beyond_90deg"] += sum(1 for p in after if p[1] and abs(p[2]) > 90)
    a["assisted_beyond_FOV"] += sum(1 for p in after if p[1] and abs(p[2]) >= 35)
    a["max_age_s_x100"] = max(a["max_age_s_x100"], int(100 * max((p[4] for p in after), default=0)))
    if case not in ex:
        ex[case] = (name, [(round(p[0], 2), p[1], None if p[2] is None else round(p[2], 1), int(p[3]), round(p[4], 2)) for p in after[:8]])
for k, v in agg.items():
    print(k, dict(v))
for k, (n, rows) in ex.items():
    print("example", n, "(t, assisted, assisted bearing deg, published cx, s since camera fix):")
    for x in rows:
        print("   ", x)

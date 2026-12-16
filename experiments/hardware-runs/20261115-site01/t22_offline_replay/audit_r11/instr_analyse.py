"""Audit r11: summarise instr_batch.py outputs. Usage: instr_analyse.py INSTR_DIR"""
import glob, json, math, sys, os
from collections import defaultdict
files = sorted(f for f in glob.glob(os.path.join(sys.argv[1], "*.json")) if not f.endswith((".res.json", "_jobs.json")))
cov = defaultdict(lambda: {"runs": 0, "prev_none": 0, "tiny_motion": 0, "zero_motion": 0, "refused": 0, "pub_unassisted": 0,
                           "pub_assisted": 0, "pub_far_unassisted": 0})
big = defaultdict(list)
jit = defaultdict(lambda: [0, 0, 0])
for f in files:
    name = os.path.basename(f)[:-5]
    case = name.split("_d")[0]
    r = json.load(open(f))
    boxes = r["boxes"]
    for fx in r["fixes"]:
        if fx[2] is not None:
            jit[case][0] += 1; jit[case][1] += abs(fx[1] - fx[2]) < 1.0; jit[case][2] += fx[1] == fx[2]
    entries = {}
    for t, last, prev, assisted, pubs, logs in r["covered"]:
        key = (round(last, 4), prev)
        e = entries.setdefault(key, {"prev": prev, "last": last, "refused": 0, "pub_u": [], "pub_a": []})
        e["refused"] += sum("covered-motion" in l for l in logs)
        f_ = (640 / 2) / math.tan(math.radians(35))
        for cx in pubs:
            b = math.degrees(math.atan2(320 - cx, f_))
            (e["pub_a"] if assisted else e["pub_u"]).append(round(b, 1))
    if entries:
        c = cov[case]; c["runs"] += 1
        for e in entries.values():
            c["prev_none"] += e["prev"] is None
            if e["prev"] is not None:
                c["tiny_motion"] += abs(e["last"] - e["prev"]) < 1.0
                c["zero_motion"] += e["last"] == e["prev"]
            c["refused"] += e["refused"] > 0
            c["pub_unassisted"] += len(e["pub_u"]); c["pub_assisted"] += len(e["pub_a"])
            c["pub_far_unassisted"] += sum(abs(b - e["last"]) > 20 for b in e["pub_u"])
            print(f"COVER {name}: last={e['last']:.1f} prev={None if e['prev'] is None else round(e['prev'], 1)} "
                  f"refusals={e['refused']} unassisted pubs={len(e['pub_u'])} (>20 from last: {sum(abs(b - e['last']) > 20 for b in e['pub_u'])}, "
                  f"range {min(e['pub_u'], default=None)}..{max(e['pub_u'], default=None)}) assisted pubs={len(e['pub_a'])}")
    for t, b, rg, fb, src, age, camb, camage in r["assist_big"]:
        near = [bb for tb, bb in boxes if abs(tb - t) <= 0.3]
        dmin = min((abs(bb - b) for bb in near), default=None)
        big[case].append((name, round(t, 2), round(b, 1), round(rg, 2), round(fb, 1), src, round(age, 2), round(camb, 1), round(camage, 2),
                          None if dmin is None else round(dmin, 1), len(near)))
print("\nfix-pair jitter per case (pairs, |d|<1deg, d==0):", dict(jit))
print("\ncovered-mode summary per case (distinct covered fixes):")
for k, v in cov.items():
    print(" ", k, v)
print("\nassist acceptances > lidar_conflict_sep from the latest fix (1cf69aa), compared with /yolo_frame boxes within 0.3 s:")
for case, rows in big.items():
    ok = sum(1 for x in rows if x[9] is not None and x[9] <= 10)
    nobox = sum(1 for x in rows if x[9] is None)
    outside = sum(1 for x in rows if abs(x[2]) >= 35)
    print(f"  {case}: {len(rows)} acceptances in {len(set(x[0] for x in rows))} runs; a box within 10 deg: {ok}; no box within 0.3 s: {nobox}; "
          f"cluster outside the camera FOV: {outside}; max step {max((abs(x[2] - x[4]) for x in rows), default=0):.1f} deg")
    for x in rows[:6]:
        print("    ", x)
    far = [x for x in rows if x[9] is not None and x[9] > 10]
    for x in far[:10]:
        print("    NO MATCHING BOX:", x)

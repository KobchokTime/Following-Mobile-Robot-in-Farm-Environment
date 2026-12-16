"""Audit r11: compare a re-run sweep summary with the committed one, row by row. Usage: compare_sweeps.py MINE THEIRS"""
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3])
keys = ("wrong", "synced", "cmd_vel", "conflict_on", "conflict_lines", "log_kinds", "md5")
rb = {(r["d"], r["p"]): r for r in b["rows"]}
diff = [(r["d"], r["p"], k) for r in a["rows"] for k in keys if r[k] != rb[(r["d"], r["p"])][k]]
print("runs", a["runs"], b["runs"], "| wrong", a["wrong_runs"], b["wrong_runs"], "| conflict runs", a["runs_with_conflict"], b["runs_with_conflict"],
      "| synced", a["synced_total"], b["synced_total"], "| md5_consistent", a["md5_consistent"], b["md5_consistent"])
print("stamps equal:", {k: a[k] == b[k] for k in ("md5", "bag_md5", "sweep_md5", "params", "args", "log_kind_runs")})
print("row fields differing:", len(diff), diff[:10])
print("log_kind_runs", a["log_kind_runs"])
print("covered-motion runs:", [(r["d"], r["p"]) for r in a["rows"] if (r["log_kinds"] or {}).get("[CONFLICT] covered-motion")])

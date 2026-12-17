#!/usr/bin/env python3
"""Check the local runner against the CI twin: every scenario, seeds 0-4, same robot code.

    python runner/compare_with_ci.py --attempts 5 --jobs 8 --out validation

CI rows come from git (two attempts of GitHub Actions run 48965764105 on db0cc7b). The two CI attempts
also disagree with each other, so their disagreement is the yardstick for the local runner's.
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import code_store

HERE = Path(__file__).resolve().parent
ROWS_COMMIT = "19d88b8"
ROWS = "experiments/hardware-runs/20261115-site01/t22_offline_replay/twin_full_rows_db0cc7b{}.json"
MEASURES = ("final_gap_m", "target_visible_share", "max_abs_target_bearing_deg", "published")


def ci_rows() -> list[dict]:
    repo = code_store.STUDIO.parent
    out = []
    for suffix in ("", "_attempt2"):
        rows = json.loads(code_store._git(repo, "cat-file", "blob", f"{ROWS_COMMIT}:{ROWS.format(suffix)}"))
        out.append({(r["scenario"], r["seed"]): r for r in rows})
    return out


def local_row(scenario: str, seed: int, attempt: int, root: Path) -> dict:
    out = root / f"{scenario}_s{seed}_a{attempt}"
    done = subprocess.run([sys.executable, str(HERE / "local_twin.py"), "run", "--code", "r12", "--scenario", scenario,
                           "--seed", str(seed), "--attempt", str(attempt), "--out", str(out)],
                          capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise RuntimeError(f"{scenario} s{seed} a{attempt}: {done.stderr[-800:]}")
    r = json.loads(done.stdout.splitlines()[-1])["result"]
    return {"scenario": scenario, "seed": seed, "attempt": attempt, "pass_": r["passed"], "contact": r["contact"],
            **{m: r.get(m) for m in MEASURES}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--attempts", type=int, default=5)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--out", type=Path, default=code_store.STUDIO / "validation")
    args = ap.parse_args()
    ci = ci_rows()
    keys = sorted(ci[0])
    code_store.export("r12")
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(lambda j: local_row(*j, Path(tmp)),
                             [(sc, sd, a) for a in range(1, args.attempts + 1) for sc, sd in keys]))
    local = [{(r["scenario"], r["seed"]): r for r in rows if r["attempt"] == a} for a in range(1, args.attempts + 1)]

    sets = [("CI attempt 1", ci[0]), ("CI attempt 2", ci[1])] + [(f"local attempt {i + 1}", s) for i, s in enumerate(local)]
    lines = ["# Local runner against the CI twin", "",
             "Robot code db0cc7b, every scenario, seeds 0-4, `mps` bridge, realism on. Simulation only.",
             "CI rows: GitHub Actions run 48965764105, attempts 1 and 2. Written by `runner/compare_with_ci.py`.", "",
             "| Set | Passed | Contacts |", "| --- | --- | --- |"]
    for name, s in sets:
        lines.append(f"| {name} | {sum(r['pass_'] for r in s.values())}/{len(s)} | {sum(r['contact'] for r in s.values())} |")

    def agree(a, b):
        return sum(a[k]["pass_"] == b[k]["pass_"] for k in keys)

    lines += ["", "Runs with the same pass/fail result:", "",
              f"- CI attempt 1 and CI attempt 2: {agree(*ci)}/{len(keys)}"]
    lines += [f"- local attempt {i + 1} and CI attempt {j + 1}: {agree(s, c)}/{len(keys)}"
              for i, s in enumerate(local) for j, c in enumerate(ci)]

    lines += ["", "Median absolute difference per run (the CI pair is the twin's own run-to-run noise):", "",
              "| Measure | CI 1 - CI 2 | local - CI (all pairs) |", "| --- | --- | --- |"]
    for m in MEASURES:
        noise = statistics.median(abs(ci[0][k][m] - ci[1][k][m]) for k in keys)
        ours = statistics.median(abs(s[k][m] - c[k][m]) for s in local for c in ci for k in keys)
        lines.append(f"| {m} | {noise:.3f} | {ours:.3f} |")

    lines += ["", "Passed runs per scenario (of 5):", "",
              "| Scenario | " + " | ".join(n for n, _ in sets) + " |", "| --- |" + " --- |" * len(sets)]
    for sc in sorted({k[0] for k in keys}):
        lines.append(f"| {sc} | " + " | ".join(str(sum(r["pass_"] for k, r in s.items() if k[0] == sc)) for _, s in sets) + " |")

    # pass/fail hides this: a run that ends far from its target fails in another way than one that missed 90 %
    groups = [("CI", ci), ("local", local)]
    lost = {sc: [[r["final_gap_m"] > 2.0 for s in sets_ for k, r in s.items() if k[0] == sc] for _, sets_ in groups]
            for sc in sorted({k[0] for k in keys})}
    lines += ["", "Runs that ended more than 2 m from the target, so the robot lost it for good (scenarios without any are left out):", "",
              "| Scenario | CI | local |", "| --- | --- | --- |"]
    lines += [f"| {sc} | " + " | ".join(f"{sum(v)}/{len(v)}" for v in pair) + " |" for sc, pair in lost.items() if any(map(any, pair))]
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "local_vs_ci.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (args.out / "local_rows.json").write_text("[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]\n",
                                              encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())

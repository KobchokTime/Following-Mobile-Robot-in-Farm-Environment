"""Audit r11: apply one textual mutation to an exported 1cf69aa tree and run the unit suite against it.
Usage: mutate.py EXPORT_ROOT WORK_DIR NAME
Writes WORK_DIR/NAME/ (a full copy of the export with the mutated node), NAME.diff and NAME.tests.txt.
Mutations are exact string replacements on ros2_yolo_ws/scripts/Image/sync_fusion_node.py (CRLF kept)."""
import difflib, shutil, subprocess, sys
from pathlib import Path
MUTS = {
 # covered-motion guard never armed: prev bearing never recorded
 "M1_prev_never_set": [("self.prev_camera_bearing = old_bearing if old_fix is not None and ty - old_fix <= 1.0 else None",
                        "self.prev_camera_bearing = None")],
 # 1.0 s pairing window dropped: a stale previous bearing is kept forever
 "M2_no_1s_window": [("old_bearing if old_fix is not None and ty - old_fix <= 1.0 else None",
                      "old_bearing if old_fix is not None else None")],
 # prev taken after the overwrite (prev == last, product 0, refuses both sides)
 "M3_prev_after_overwrite": [("old_bearing if old_fix is not None and ty - old_fix <= 1.0 else None",
                              "bearing if old_fix is not None and ty - old_fix <= 1.0 else None")],
 # stationary camera treated as 'with motion' (product 0 allowed)
 "M4_strict_lt": [("(bearing - self.last_camera_bearing) <= 0)", "(bearing - self.last_camera_bearing) < 0)")],
 # assist fix qualifies for edge_exit again (round-10 finding 2 reopened)
 "M5_assist_edge_exit": [("edge_exit = (fix_source == 'camera' and abs(fix_bearing)", "edge_exit = (abs(fix_bearing)")],
 # covered-motion guard removed entirely
 "M6_no_covered_guard": [("                if against_motion:\r\n", "                if False and against_motion:\r\n")],
}
src_root, work, name = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
dst = work / name
if dst.exists():
    shutil.rmtree(dst)
shutil.copytree(src_root, dst, ignore=shutil.ignore_patterns("__pycache__"))
node = dst / "ros2_yolo_ws/scripts/Image/sync_fusion_node.py"
orig = node.read_bytes().decode("utf-8")
text = orig
for old, new in MUTS[name]:
    assert text.count(old) == 1, (name, old, text.count(old))
    text = text.replace(old, new)
node.write_bytes(text.encode("utf-8"))
diff = "".join(difflib.unified_diff(orig.replace("\r\n", "\n").splitlines(True), text.replace("\r\n", "\n").splitlines(True),
                                    "a/sync_fusion_node.py", "b/sync_fusion_node.py"))
(work / f"{name}.diff").write_text(diff, encoding="utf-8")
r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "."], cwd=dst / "tests",
                   capture_output=True, text=True)
lines = [l for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:", "Ran ", "OK", "FAILED"))]
(work / f"{name}.tests.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(name, *lines, sep="\n  ")

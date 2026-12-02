#!/bin/bash
# One-command preparation of the robot for robot-day part A (step 0 of run_sheet_part_a_th.md).
# Safe to run more than once. It never deletes anything and never starts the drive bridge.
#
# usage: setup_robot_day.sh
#
# What it does:
#   1. checks free disk space (wants >= 5 GB);
#   2. fetches codex/robot/t22-edge-track and claude/robot-day-part-a into the existing clone
#      ~/robot-follow-clean-20261107 and adds a worktree ~/robot-follow-t22-33d4a0e at 33d4a0e;
#   3. switches that worktree's recorder from MCAP to sqlite3 if the MCAP plugin is not installed;
#   4. copies the part A tools into ~ (start_part_a.sh, check_part_a.py, robot_spec.sh, cpu_log.sh,
#      lidar_health.py, e6_check.py) straight from git, so they match the pushed branch;
#   5. checks the Python imports in ~/openvino_env and lists the YOLO OpenVINO models with their input size.
# It prints PASS / WARN / FAIL per item and exits 1 if anything FAILed.

CLONE="$HOME/robot-follow-clean-20261107"
T22_DIR="$HOME/robot-follow-t22-33d4a0e"
T22_SHA="33d4a0e"
TOOLS_REF="origin/claude/robot-day-part-a"
A="experiments/hardware-runs/next-robot-day-part-a"
S="experiments/hardware-runs/20261115-site01"
FAILS=0
pass() { echo "PASS  $*"; }
warn() { echo "WARN  $*"; }
fail() { echo "FAIL  $*"; FAILS=$((FAILS + 1)); }

# 1. disk
free_gb=$(df -BG --output=avail / | tail -1 | tr -dc '0-9')
if [ "${free_gb:-0}" -ge 5 ]; then pass "disk: ${free_gb} GB free"
else warn "disk: only ${free_gb} GB free (want >= 5). Move old recordings off ONLY when Time says so; the 2026-11-07 and 2026-11-15 data are on the laptop (check the md5 manifests)."; fi

# 2. code
if [ ! -d "$CLONE/.git" ]; then fail "no git clone at $CLONE"; else
  if git -C "$CLONE" fetch -q origin codex/robot/t22-edge-track claude/robot-day-part-a 2>/dev/null; then
    pass "fetched T22 and part A branches"
  else
    warn "git fetch failed (no network or no credentials). Copy the tools by hand: see the run sheet, step 0"
  fi
  if [ -d "$T22_DIR" ]; then
    pass "worktree exists: $T22_DIR"
  elif git -C "$CLONE" cat-file -e "$T22_SHA^{commit}" 2>/dev/null; then
    git -C "$CLONE" worktree add -q "$T22_DIR" "$T22_SHA" && pass "worktree added: $T22_DIR" || fail "could not add worktree $T22_DIR"
  else
    fail "commit $T22_SHA not in $CLONE (fetch failed?)"
  fi
  if [ -d "$T22_DIR" ]; then
    head=$(git -C "$T22_DIR" rev-parse --short HEAD)
    [ "$head" = "$T22_SHA" ] && pass "T22 worktree HEAD = $head" || fail "T22 worktree HEAD = $head, expected $T22_SHA"
    changed=$(git -C "$T22_DIR" status --porcelain | grep -v 'record_robot_day.sh' | wc -l)
    [ "$changed" -eq 0 ] && pass "T22 worktree clean (apart from the recorder patch)" || warn "T22 worktree has $changed changed files: git -C $T22_DIR status"
  fi
fi

# 3. recorder storage
REC="$T22_DIR/ros2_yolo_ws/scripts/record_robot_day.sh"
if [ -f "$REC" ]; then
  if dpkg -s ros-humble-rosbag2-storage-mcap >/dev/null 2>&1; then
    pass "MCAP plugin installed; recorder left on MCAP"
  elif grep -q -- '--storage mcap' "$REC"; then
    sed -i 's/--storage mcap/--storage sqlite3/g; s/"storage_id": "mcap"/"storage_id": "sqlite3"/' "$REC" \
      && pass "recorder switched to sqlite3 (no MCAP plugin)" || fail "could not patch $REC"
  else
    pass "recorder already on sqlite3"
  fi
fi

# 4. tools
copy_tool() {  # copy_tool REPO_PATH DEST
  if git -C "$CLONE" show "$TOOLS_REF:$1" > "$2.tmp" 2>/dev/null; then mv "$2.tmp" "$2"; chmod +x "$2"; pass "tool: $2"
  else rm -f "$2.tmp"; if [ -f "$2" ]; then warn "tool: kept existing $2 (could not read $1 from git)"; else fail "tool missing: $2"; fi; fi
}
copy_tool "$A/start_part_a.sh"   "$HOME/start_part_a.sh"
copy_tool "$A/check_part_a.py"   "$HOME/check_part_a.py"
copy_tool "$A/robot_spec.sh"     "$HOME/robot_spec.sh"
copy_tool "$A/cpu_log.sh"        "$HOME/cpu_log.sh"
copy_tool "$S/lidar_health.py"   "$HOME/lidar_health.py"
copy_tool "$S/e6_check.py"       "$HOME/e6_check.py"

# 5. python and models
source /opt/ros/humble/setup.bash 2>/dev/null
source "$HOME/ydlidar_ros2_ws/install/setup.bash" 2>/dev/null || warn "no ~/ydlidar_ros2_ws/install/setup.bash"
if source "$HOME/openvino_env/bin/activate" 2>/dev/null; then
  if python3 -c "import rclpy, cv_bridge, ultralytics, numpy, rosbag2_py, openvino" 2>/dev/null; then pass "python imports ok"
  else fail "python imports: run python3 -c 'import rclpy, cv_bridge, ultralytics, numpy, rosbag2_py, openvino' to see which"; fi
else fail "no venv at ~/openvino_env"; fi
found=0
for d in "$HOME"/*openvino_model* "$HOME"/*/*openvino_model*; do
  [ -f "$d/metadata.yaml" ] || continue
  found=1
  sz=$(python3 - "$d/metadata.yaml" <<'PY' 2>/dev/null
import sys, yaml
m = yaml.safe_load(open(sys.argv[1]))
print(m.get("imgsz"), m.get("task"), "int8" if m.get("args", {}).get("int8") else "fp")
PY
)
  echo "INFO  model $d : imgsz/task/precision = ${sz:-?}"
done
[ $found = 1 ] || warn "no *openvino_model* folder with metadata.yaml under ~"
ls -d "$HOME"/*openvino_model* "$HOME"/*/*openvino_model* 2>/dev/null | grep -q 320 \
  && pass "a 320 px model folder exists (for E3 at 320, step 2b)" \
  || warn "no 320 px YOLO model found; step 2b needs one (pre_field_checklist_th.md shows how to export it)"

echo
[ $FAILS -eq 0 ] && echo "setup finished: no FAIL" || echo "setup finished: $FAILS FAIL(s), fix before step 1"
exit $([ $FAILS -eq 0 ] && echo 0 || echo 1)

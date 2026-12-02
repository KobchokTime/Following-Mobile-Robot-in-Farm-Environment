#!/bin/bash
# Record the robot computer's hardware and software spec as a Markdown file. Read-only: it changes
# nothing, needs no sudo, and skips any command that is not installed.
#
# usage: robot_spec.sh [--bench]
#   --bench  also time YOLOv8n with OpenVINO benchmark_app on CPU (and GPU if OpenVINO lists one),
#            about 1 minute. Run it with the follow pipeline stopped, or the numbers are meaningless.
#
# Output: ~/robot_spec_<UTC timestamp>.md. Copy it to the laptop and commit it next to the run log.
# It deliberately leaves out IP/MAC addresses and the board serial number.

BENCH=0; [ "$1" = "--bench" ] && BENCH=1
MODEL_DIR="${MODEL_DIR:-$HOME/yolov8n_openvino_model}"
OUT="$HOME/robot_spec_$(date -u +%Y%m%dT%H%M%SZ).md"
VENV="$HOME/openvino_env/bin/activate"

have() { command -v "$1" >/dev/null 2>&1; }
# sec TITLE -- runs the rest of the arguments as one shell command and fences its output
sec() {
  local title="$1"; shift
  { echo; echo "## $title"; echo; echo '```'; bash -c "$*" 2>&1 | head -n 120; echo '```'; } >> "$OUT"
}

{
  echo "# Robot computer spec"
  echo
  echo "- Recorded (UTC): $(date -u '+%Y-%m-%d %H:%M:%S')"
  echo "- Script: experiments/hardware-runs/next-robot-day-part-a/robot_spec.sh"
  echo "- Benchmark run: $([ $BENCH = 1 ] && echo yes || echo no)"
} > "$OUT"

sec "Board (DMI)" 'for f in sys_vendor product_name product_version board_vendor board_name board_version bios_vendor bios_version bios_date; do printf "%-16s %s\n" "$f" "$(cat /sys/class/dmi/id/$f 2>/dev/null || echo -)"; done'
sec "CPU" 'lscpu 2>/dev/null | grep -E "^(Architecture|Model name|CPU\(s\)|Thread|Core|Socket|CPU max MHz|CPU min MHz|L2 cache|L3 cache|Flags)" | sed -E "s/^(Flags:).*/\1 (avx2: $(grep -qw avx2 /proc/cpuinfo && echo yes || echo no), avx512: $(grep -qw avx512f /proc/cpuinfo && echo yes || echo no), sse4_2: $(grep -qw sse4_2 /proc/cpuinfo && echo yes || echo no))/"'
sec "CPU frequency governor and temperatures" 'echo "governor: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo -)"; for z in /sys/class/thermal/thermal_zone*; do [ -r "$z/temp" ] && printf "%-20s %s C\n" "$(cat $z/type)" "$(( $(cat $z/temp) / 1000 ))"; done'
sec "Memory" 'free -h; echo; swapon --show 2>/dev/null || true'
sec "Storage" 'lsblk -d -o NAME,SIZE,MODEL,ROTA,TRAN,TYPE 2>/dev/null; echo; df -h / /home 2>/dev/null | uniq; echo; du -sh ~/robot_day_recordings 2>/dev/null || echo "no ~/robot_day_recordings"'
sec "Operating system" 'grep -E "^(PRETTY_NAME|VERSION_ID)=" /etc/os-release; echo "kernel: $(uname -r)"; echo "arch:   $(uname -m)"; echo "uptime: $(uptime -p 2>/dev/null)"'
sec "Graphics (for the OpenVINO GPU plugin)" 'lspci 2>/dev/null | grep -iE "vga|display|3d" || echo "lspci not available"; echo; ls -l /dev/dri 2>/dev/null || echo "no /dev/dri"; echo; id -nG; echo; if command -v clinfo >/dev/null; then clinfo -l 2>&1; else echo "clinfo not installed"; fi'
sec "USB devices" 'lsusb 2>/dev/null || echo "lsusb not available"; echo; ls -l /dev/serial/by-id 2>/dev/null || echo "no /dev/serial/by-id"; echo; ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null'
sec "Camera" 'if command -v v4l2-ctl >/dev/null; then v4l2-ctl --list-devices; echo; v4l2-ctl -d /dev/video0 --list-formats-ext | grep -E "Pixel Format|Size|Interval" | head -60; echo; v4l2-ctl -d /dev/video0 --get-ctrl=exposure_auto,exposure_absolute,white_balance_temperature_auto,focus_auto,power_line_frequency 2>&1; else echo "v4l2-ctl not installed (sudo apt install v4l-utils)"; fi'
sec "ROS 2" 'source /opt/ros/humble/setup.bash 2>/dev/null; echo "ROS_DISTRO=${ROS_DISTRO:-unset}  RMW_IMPLEMENTATION=${RMW_IMPLEMENTATION:-default}  ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-0}"; dpkg-query -W -f="\${Package} \${Version}\n" "ros-humble-ros-base" "ros-humble-desktop" "ros-humble-slam-toolbox" "ros-humble-v4l2-camera" "ros-humble-rosbag2-storage-mcap" 2>/dev/null || true; echo; ls -d ~/ydlidar_ros2_ws ~/robot-follow-* ~/robot-code 2>/dev/null'
sec "Code checkouts" 'for d in ~/robot-follow-* ~/robot-code; do [ -d "$d/.git" ] && echo "$d: $(git -C "$d" rev-parse --abbrev-ref HEAD) @ $(git -C "$d" rev-parse --short HEAD), $(git -C "$d" status --porcelain | wc -l) changed files"; done'
sec "Python environment (~/openvino_env)" "source '$VENV' 2>/dev/null || echo 'venv not found'; python3 --version; python3 -m pip list 2>/dev/null | grep -iE '^(openvino|openvino-dev|nncf|ultralytics|torch|torchvision|numpy|opencv|onnx|minimalmodbus|rosbags) ' || true"
sec "OpenVINO devices" "source '$VENV' 2>/dev/null; python3 - <<'PY'
import openvino as ov
core = ov.Core()
print('openvino', ov.__version__)
for d in core.available_devices:
    try:
        name = core.get_property(d, 'FULL_DEVICE_NAME')
    except Exception as e:  # noqa: BLE001
        name = f'? ({e})'
    print(f'{d}: {name}')
PY"
sec "YOLO model files" "ls -l '$MODEL_DIR' 2>/dev/null || echo 'model dir not found: $MODEL_DIR'; grep -E 'imgsz|batch|half|int8|dynamic' '$MODEL_DIR/metadata.yaml' 2>/dev/null || true"

if [ $BENCH = 1 ]; then
  for dev in CPU GPU; do
    sec "benchmark_app $dev, latency hint, 15 s" "source '$VENV' 2>/dev/null
      if ! command -v benchmark_app >/dev/null; then echo 'benchmark_app not found in the venv'; exit 0; fi
      if [ $dev = GPU ] && ! python3 -c 'import openvino as ov, sys; sys.exit(0 if \"GPU\" in ov.Core().available_devices else 1)'; then echo 'no GPU device in OpenVINO, skipped'; exit 0; fi
      xml=\$(ls '$MODEL_DIR'/*.xml 2>/dev/null | head -1); [ -n \"\$xml\" ] || { echo 'no .xml model'; exit 0; }
      benchmark_app -m \"\$xml\" -d $dev -hint latency -t 15 2>&1 | grep -E 'Latency|Median|Average|Min|Max|Throughput|Count|Input|shape' "
  done
fi

echo "wrote $OUT"

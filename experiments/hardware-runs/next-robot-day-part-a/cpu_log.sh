#!/bin/bash
# Log CPU load, memory, CPU clock and temperatures every 2 s to a CSV, to see whether the UP Board
# keeps up while the whole pipeline runs (and whether it throttles when hot). Read-only.
#
# usage: cpu_log.sh [LABEL]          stop with Ctrl-C
# Output: ~/cpu_log_<UTC timestamp>_<LABEL>.csv
# Columns: utc, cpu_busy_pct (all cores), load1, mem_used_mb, mem_total_mb, cpu_mhz_avg, max_temp_c,
#          yolo_cpu_pct (the ros2_yolo_live.py process, % of one core), label

LABEL="${1:-session}"
OUT="$HOME/cpu_log_$(date -u +%Y%m%dT%H%M%SZ)_${LABEL}.csv"
echo "utc,cpu_busy_pct,load1,mem_used_mb,mem_total_mb,cpu_mhz_avg,max_temp_c,yolo_cpu_pct,label" > "$OUT"
echo "logging to $OUT (Ctrl-C to stop)"

read_cpu() { awk '/^cpu /{idle=$5+$6; tot=0; for(i=2;i<=NF;i++) tot+=$i; print tot, idle}' /proc/stat; }
HZ=$(getconf CLK_TCK)
yolo_ticks() {  # utime+stime of all ros2_yolo_live.py processes, in clock ticks
  local s=0 p
  for p in $(pgrep -f ros2_yolo_live.py); do
    s=$(( s + $(awk '{print $14 + $15}' "/proc/$p/stat" 2>/dev/null || echo 0) ))
  done
  echo $s
}
read -r t0 i0 < <(read_cpu)
y0=$(yolo_ticks); s0=$(date +%s.%N)
while sleep 2; do
  read -r t1 i1 < <(read_cpu)
  dt=$((t1 - t0)); di=$((i1 - i0)); t0=$t1; i0=$i1
  busy=$([ $dt -gt 0 ] && echo $(( (100 * (dt - di)) / dt )) || echo 0)
  load1=$(cut -d' ' -f1 /proc/loadavg)
  read -r mtot mavail < <(awk '/MemTotal/{t=$2}/MemAvailable/{a=$2}END{print int(t/1024), int(a/1024)}' /proc/meminfo)
  mhz=$(awk -F: '/cpu MHz/{s+=$2; n++} END{if(n) printf "%d", s/n; else print ""}' /proc/cpuinfo)
  temp=""
  for z in /sys/class/thermal/thermal_zone*/temp; do
    [ -r "$z" ] || continue; v=$(( $(cat "$z") / 1000 )); [ -z "$temp" ] || [ "$v" -gt "$temp" ] && temp=$v
  done
  y1=$(yolo_ticks); s1=$(date +%s.%N)
  yolo=$(awk -v d=$((y1 - y0)) -v hz="$HZ" -v a="$s0" -v b="$s1" 'BEGIN{ if (d < 0) d = 0; printf "%.0f", 100 * d / hz / (b - a) }')
  y0=$y1; s0=$s1
  echo "$(date -u +%H:%M:%S),$busy,$load1,$((mtot - mavail)),$mtot,$mhz,$temp,$yolo,$LABEL" >> "$OUT"
done

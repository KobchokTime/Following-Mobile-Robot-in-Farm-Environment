#!/bin/bash
# Robot-day part A: perception only. The drive bridge is never started by this script.
# usage: start_part_a.sh [sector|bearing]
# Code: codex/robot/t22-edge-track @ 33d4a0e (T22 round 9) in its own worktree, LiDAR mount of 2026-11-15.
# That branch does not yet contain the field forward-direction fix (026fe17), so it must not drive the wheels.
source /opt/ros/humble/setup.bash
source ~/ydlidar_ros2_ws/install/setup.bash
source ~/openvino_env/bin/activate
cd ~/robot-follow-t22-33d4a0e || exit 1
[ "$(git rev-parse --short HEAD)" = "33d4a0e" ] || { echo "HEAD is not 33d4a0e"; exit 1; }
CAM="/opt/ros/humble/lib/v4l2_camera/v4l2_camera_node --ros-args -p video_device:=/dev/video0"
LID="ros2 launch ydlidar_ros2_driver x3_ydlidar_launch.py params_file:=/home/yakgreen001/ydlidar_tmini.yaml"
# LiDAR at 0.70-0.73 m since 2026-11-15; camera vs LiDAR bearing offset 6.2 deg (lidar_mount_change.md)
LIDAR_TF="lidar_angle_offset_deg:=6.2 lidar_angle_sign:=-1.0"
STEER="${1:-sector}"
case "$STEER" in sector|bearing) ;; *) echo "steer must be sector or bearing"; exit 2 ;; esac
# MODEL_PATH=<folder> switches the YOLO OpenVINO model (step 2b: the 320 px export). Default: launch default.
MODEL_ARG=""
if [ -n "$MODEL_PATH" ]; then
  [ -f "$MODEL_PATH/metadata.yaml" ] || { echo "no metadata.yaml in MODEL_PATH=$MODEL_PATH"; exit 1; }
  MODEL_ARG="model_path:=${MODEL_PATH%/}/"
  echo "YOLO model: $MODEL_PATH"
fi
exec ros2 launch ros2_yolo_ws/launch/follow_bringup.launch.py bridge:=false $LIDAR_TF \
     steer_mode:=$STEER $MODEL_ARG camera_cmd:="$CAM" lidar_cmd:="$LID"

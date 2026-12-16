set -e
S="C:/Users/Time/AppData/Local/Temp/claude/53ec1b726144c09b/4e2abf63-0ae0-4bcd-8cc5-7bd4e1f68040/scratchpad"; E="C:/Users/Time/Documents/GitHub/Following-Mobile-Robot-in-Farm-Environment/.claude/worktrees/test-ssh-humsai-67e424/experiments/hardware-runs/20261115-site01/t22_offline_replay"; PY="C:/Users/Time/AppData/Local/Temp/claude/53ec1b726144c09b/4e2abf63-0ae0-4bcd-8cc5-7bd4e1f68040/scratchpad/venv3/Scripts/python.exe"; BAG="C:/Users/Time/Documents/robot_day_data/20261115-site01/20261115T060903Z_e6_session"
go() { "$PY" "$E/round12/sweep4.py" "$PY" "$E/round14/replay6.py" "$BAG" "$S/r14/code_10e49a0/ros2_yolo_ws/scripts" "$S/r14/sweep_r14_$1" "${@:2}"; }
go nodrop
go drop4 --drop 587.20 587.80
go inject --drop 587.38 587.80 --inject 587.85 460
go drop3 --drop 587.38 587.80
go drop2 --drop 587.55 587.80
go drop1 --drop 587.70 587.80

@echo off
cd /d "%~dp0"
python -B bench.py --yolo-lab --open
if errorlevel 1 pause

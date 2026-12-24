@echo off
cd /d "%~dp0"
python -B -X utf8 trajectory_run.py --open
if errorlevel 1 pause

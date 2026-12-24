@echo off
cd /d "%~dp0"
python -B -X utf8 guard_run.py --open
if errorlevel 1 pause





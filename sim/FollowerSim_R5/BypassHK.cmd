@echo off
cd /d "%~dp0"
python -B -X utf8 route_run.py --open
if errorlevel 1 pause


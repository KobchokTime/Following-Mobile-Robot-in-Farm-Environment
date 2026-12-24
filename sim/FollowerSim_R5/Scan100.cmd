@echo off
cd /d "%~dp0"
python -B scan_run.py --open
if errorlevel 1 pause

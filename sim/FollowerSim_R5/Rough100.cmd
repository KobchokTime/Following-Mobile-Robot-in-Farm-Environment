@echo off
cd /d "%~dp0"
python -B rough_run.py --open
if errorlevel 1 pause

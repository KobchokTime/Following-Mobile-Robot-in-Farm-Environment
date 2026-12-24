@echo off
cd /d "%~dp0"
python -B holdout.py --open
if errorlevel 1 pause

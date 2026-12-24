@echo off
cd /d "%~dp0"
python -B tracking.py --open
if errorlevel 1 pause

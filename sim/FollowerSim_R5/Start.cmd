@echo off
cd /d "%~dp0"
python -B bench.py --open
if errorlevel 1 pause

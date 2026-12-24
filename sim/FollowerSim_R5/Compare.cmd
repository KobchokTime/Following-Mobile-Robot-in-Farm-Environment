@echo off
cd /d "%~dp0"
python -B compare.py --open
if errorlevel 1 pause

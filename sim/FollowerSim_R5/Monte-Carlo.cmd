@echo off
cd /d "%~dp0"
python -B monte.py --open
if errorlevel 1 pause

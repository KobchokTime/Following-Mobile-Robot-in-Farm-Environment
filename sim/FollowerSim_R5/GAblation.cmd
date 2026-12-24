@echo off
cd /d "%~dp0"
python -B -X utf8 g_study.py --open
if errorlevel 1 pause

@echo off
cd /d "%~dp0"
if not exist deps\ultralytics\__init__.py (
 python -m pip install --only-binary=:all: --target deps -r requirements.txt
 if errorlevel 1 goto fail
)
python serve.py --open
if not errorlevel 1 exit /b 0
:fail
pause
exit /b 1

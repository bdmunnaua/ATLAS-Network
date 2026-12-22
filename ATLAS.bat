@echo off
setlocal
cd /d "%~dp0"
if not exist "atlas-v4.sqlite" (echo Ledger missing. See RECOVERY.md. & pause & exit /b 1)
python -B control.py launch
if errorlevel 1 (pause & exit /b 1)
python -B control.py monitor
if errorlevel 1 pause

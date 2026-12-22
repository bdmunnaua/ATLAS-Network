@echo off
setlocal
cd /d "%~dp0"
call wrangler.cmd login
if errorlevel 1 (pause & exit /b 1)
python -B cloud.py reports
if errorlevel 1 (pause & exit /b 1)
call ATLAS.bat

@echo off
setlocal
cd /d "%~dp0"
python -B buy.py
if errorlevel 1 pause

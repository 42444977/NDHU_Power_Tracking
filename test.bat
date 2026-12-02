@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo === 只查詢，不發 Discord ===
".venv\Scripts\python.exe" check_power.py --test
echo.
echo === 實際發一則到 Discord ===
".venv\Scripts\python.exe" check_power.py
pause

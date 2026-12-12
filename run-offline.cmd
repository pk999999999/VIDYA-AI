@echo off
cd /d "%~dp0"
set SIGNALCUT_OFFLINE=1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
pause

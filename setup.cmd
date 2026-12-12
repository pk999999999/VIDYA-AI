@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt
if errorlevel 1 goto end
call npm.cmd ci
if errorlevel 1 goto end
node scripts/build-frontend.mjs
:end
pause

@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set /p "relay_version="<VERSION
echo codex-DSH-bridge v%relay_version% for Windows
echo Close DSH Desktop first. This installs two user skills, a local desktop
echo plugin and a conditional Codex instruction. Missing Python dependencies
echo will be installed using pip. No account or model is invoked.
choice /C YN /N /M "Continue? [Y/N] "
if errorlevel 2 exit /b 1
python -B -X utf8 setup_relay.py install --install-deps
set "result=%ERRORLEVEL%"
if not "%result%"=="0" echo Setup failed. Check the message above and the README.
pause
exit /b %result%

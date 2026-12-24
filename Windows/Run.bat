@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run.ps1"
if errorlevel 1 echo Platform startup failed. Review the message above.
pause

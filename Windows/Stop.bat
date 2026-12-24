@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Stop.ps1"
if errorlevel 1 echo Platform shutdown failed. Review the message above.
pause

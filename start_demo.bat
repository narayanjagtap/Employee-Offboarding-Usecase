@echo off
rem Double-click to start the whole SupportFlo offboarding demo and open the Control Centre.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_demo.ps1" -Open
pause

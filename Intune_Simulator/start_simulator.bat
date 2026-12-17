@echo off
cd /d "%~dp0"
rem Uses a local virtual environment (bare "python" is not on PATH on every demo laptop).
if not exist .venv ( py -3.11 -m venv .venv && .venv\Scripts\python -m pip install -q -r requirements.txt )
echo Starting Microsoft Intune Simulator on http://127.0.0.1:5001/ ...
.venv\Scripts\python start.py
pause

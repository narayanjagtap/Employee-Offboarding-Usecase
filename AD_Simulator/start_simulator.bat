@echo off
title Active Directory Domain Services Simulator v2.1
color 0A
cd /d "%~dp0"

echo ======================================================================
echo           Active Directory Domain Services REST Simulator
echo ======================================================================
echo.

rem Uses a local virtual environment (bare "python" is not on PATH on every demo laptop).
if not exist .venv\Scripts\python.exe (
    echo [*] Creating local virtual environment .venv with Python 3.11 ...
    py -3.11 -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Could not create .venv. Install Python 3.11 ^(py launcher^) from https://www.python.org/
        pause
        exit /b 1
    )
)

.venv\Scripts\python -c "import flask, requests" >nul 2>nul
if errorlevel 1 (
    echo [*] Installing required packages into .venv ...
    .venv\Scripts\python -m pip install -q -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install dependencies.
        pause
        exit /b 1
    )
)

echo.
echo ======================================================================
echo  Starting Active Directory REST Simulator ^& Web Portal
echo  Portal:      http://127.0.0.1:5000/
echo  Offboarding: http://127.0.0.1:5000/#offboarding
echo  Health:      http://127.0.0.1:5000/health
echo  Press CTRL+C in this window to stop the simulator.
echo ======================================================================
echo.

start "" cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:5000/"

.venv\Scripts\python ad_rest_server.py

pause

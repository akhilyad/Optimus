@echo off
title Optimus - AI Job Application Autopilot
color 0B
echo.
echo  =========================================
echo   OPTIMUS - AI Job Application Autopilot
echo  =========================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3.10+
    pause
    exit /b 1
)

:: Create virtual environment if needed
if not exist "venv\" (
    echo [*] Creating virtual environment...
    python -m venv venv
)

:: Activate venv
call venv\Scripts\activate.bat

:: Install dependencies
echo [*] Checking dependencies...
pip install -r requirements.txt -q --disable-pip-version-check

:: Create data directories
if not exist "data\" mkdir data
if not exist "data\resumes\" mkdir data\resumes
if not exist "static\img\" mkdir static\img

:: Start application
echo.
echo [*] Starting Optimus server...
echo [*] Open your browser at: http://localhost:5000
echo.
python app.py

pause

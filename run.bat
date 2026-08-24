@echo off
title Vortex AI Video Upscaler Launcher
echo ======================================================================
echo             VORTEX AI VIDEO UPSCALER LAUNCHER
echo ======================================================================
cd /d "%~dp0"

:: Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 goto NoPython

:: Check if venv exists, if not create it
if exist venv\Scripts\activate.bat goto ActivateVenv

echo [*] Creating isolated Python virtual environment...
python -m venv venv
if errorlevel 1 goto VenvFailed
echo [+] Virtual environment created successfully!

:ActivateVenv
:: Activate venv and run bootstrapper and main server
echo [*] Activating virtual environment...
call venv\Scripts\activate

echo [*] Checking packages and downloading dependencies...
python app\bootstrapper.py
if errorlevel 1 goto RunFailed

echo [*] Starting Vortex Desktop Application...
python app\main.py
if errorlevel 1 goto RunFailed
exit /b 0

:NoPython
echo [-] Error: Python is not installed or not in your PATH.
echo Please install Python 3.10+ from python.org and try again.
pause
exit /b 1

:VenvFailed
echo [-] Error: Failed to create virtual environment.
pause
exit /b 1

:RunFailed
echo [-] Application stopped with an error.
pause
exit /b 1

@echo off
cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed.
    echo Download from https://www.python.org/downloads
    pause
    exit /b 1
)

python setup_gui.py

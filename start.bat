@echo off
title Book Stock Inventory Management System
cd /d "%~dp0"
echo ==========================================
echo BOOK STOCK INVENTORY MANAGEMENT SYSTEM
echo ==========================================
if not exist venv (
  echo Creating Python virtual environment...
  python -m venv venv
  if errorlevel 1 (echo Python is required. Install Python 3 and retry.& pause & exit /b 1)
)
call venv\Scripts\activate
echo Installing requirements...
python -m pip install -r requirements.txt
if errorlevel 1 (echo Dependency installation failed.& pause & exit /b 1)
echo Opening browser at http://localhost:5000
start "" http://localhost:5000
echo Starting Flask server...
python app.py
pause

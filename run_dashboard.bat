@echo off
title Global Health Explorer
cd /d "%~dp0"

echo Looking for Python...
where py >nul 2>nul
if %errorlevel%==0 (
    set PY=py
    goto found
)
where python >nul 2>nul
if %errorlevel%==0 (
    set PY=python
    goto found
)

echo.
echo Python is not installed. Installing it now with winget...
winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
echo.
echo Python installed. Please CLOSE this window and double-click run_dashboard.bat again.
pause
exit /b

:found
echo Using %PY%
%PY% --version
echo.
echo Installing the libraries (first time only, takes 1-2 minutes)...
%PY% -m pip install -r requirements.txt
echo.
echo Starting the dashboard... a browser tab will open.
echo (Keep this window open. Close it to stop the dashboard.)
%PY% -m streamlit run app.py
pause

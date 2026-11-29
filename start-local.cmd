@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo Creating the Python environment...
    py -m venv .venv
    if errorlevel 1 goto setup_failed
)

"%PYTHON%" -c "import flask, qrcode, PIL, tzdata" >nul 2>&1
if errorlevel 1 (
    echo Installing the app dependencies...
    "%PYTHON%" -m pip install -r requirements.txt
    if errorlevel 1 goto setup_failed
)

"%PYTHON%" exer2WebAppStud.py --open-browser
if errorlevel 1 goto app_failed
exit /b 0

:setup_failed
echo Setup failed. Check that Python 3 is installed and that this computer can reach PyPI.
pause
exit /b 1

:app_failed
echo The classroom app stopped with an error. See the message above.
pause
exit /b 1

@echo off
setlocal
pushd "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
    echo Python Launcher ^(py.exe^) was not found.
    echo Install 64-bit Python 3.12 or newer from https://www.python.org/downloads/windows/
    echo During setup, enable the Python Launcher option.
    pause
    exit /b 1
)

py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul
if errorlevel 1 (
    echo Python 3.12 or newer is required but was not found by py.exe.
    echo Install it from https://www.python.org/downloads/windows/
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating the EQL Combat Journal Python environment...
    py -3 -m venv .venv
    if errorlevel 1 goto :failed
)

".venv\Scripts\python.exe" -c "import PySide6" >nul 2>nul
if errorlevel 1 (
    echo Installing first-time dependencies. This can take a few minutes...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    if errorlevel 1 goto :failed
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto :failed
)

".venv\Scripts\python.exe" run.py
set "exit_code=%errorlevel%"
popd
exit /b %exit_code%

:failed
echo.
echo Setup failed. Check your internet connection and the error above.
pause
popd
exit /b 1

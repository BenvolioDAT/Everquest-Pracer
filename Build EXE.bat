@echo off
setlocal
pushd "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
    echo Python Launcher ^(py.exe^) was not found. Install Python 3.12 or newer first.
    pause
    exit /b 1
)

py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul
if errorlevel 1 (
    echo Python 3.12 or newer is required.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto :failed
)

".venv\Scripts\python.exe" -c "import PySide6, PyInstaller" >nul 2>nul
if errorlevel 1 (
    echo Installing build dependencies...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto :failed
)

".venv\Scripts\python.exe" -m PyInstaller --clean "eql-combat-journal.spec"
if errorlevel 1 goto :failed
echo.
echo Build complete: dist\EQL Combat Journal.exe
pause
popd
exit /b 0

:failed
echo.
echo The executable build failed. Review the error above.
pause
popd
exit /b 1

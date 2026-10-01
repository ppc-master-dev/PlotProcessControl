@echo off
rem Double-click launcher for Windows: starts PPC with the venv created by startup.py,
rem without a console window. A plain double-click on main.py would use the global Python,
rem which lacks PySide6, and close before the error can be read.
if not exist "%~dp0.venv\Scripts\pythonw.exe" (
    echo .venv not found - run "python startup.py" first.
    pause
    exit /b 1
)
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0main.py"

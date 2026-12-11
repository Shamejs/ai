@echo off
setlocal
set "PROJECT_ROOT=%~dp0..\.."
set "PYTHONW=%PROJECT_ROOT%\.venv\Scripts\pythonw.exe"

if not exist "%PYTHONW%" (
    echo Python vide nav atrasta: "%PYTHONW%"
    echo Atver repozitoriju VS Code un izveido vai izvelejies Python vidi.
    pause
    exit /b 1
)

start "" "%PYTHONW%" "%~dp0IMBD_app.py"

@echo off
cd /d "%~dp0"
"C:/Users/us24006/AppData/Local/Python/pythoncore-3.15-64/python.exe" live.py
if errorlevel 1 pause

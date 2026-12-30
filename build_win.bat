@echo off
REM Build the Windows EXE with PyInstaller
cd /d "%~dp0"

python -m PyInstaller --onefile --windowed --name EngineCleaner --collect-all customtkinter Main.py

pause

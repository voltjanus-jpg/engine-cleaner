@echo off
REM Build Windows EXE and Installer in one step
cd /d "%~dp0"

echo Building EXE...
python -m PyInstaller --onefile --windowed --name EngineCleaner --collect-all customtkinter Main.py

if errorlevel 1 (
    echo EXE build failed!
    pause
    exit /b 1
)

echo.
echo Building installer...
"C:\Users\patri\AppData\Local\Programs\Inno Setup 6\ISCC.exe" installer.iss

if errorlevel 1 (
    echo Installer build failed!
    pause
    exit /b 1
)

echo.
echo Done! Installer is at: installer\EngineCleanerSetup.exe
pause

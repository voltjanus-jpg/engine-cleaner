#!/bin/bash
set -e
cd "$(dirname "$0")"

# Check for python3
if ! command -v python3 &> /dev/null; then
    echo "Fehler: python3 nicht gefunden. Bitte Python 3 von python.org installieren."
    exit 1
fi

# Check for tkinter (needed for the GUI)
if ! python3 -c "import tkinter" 2>/dev/null; then
    echo "Fehler: tkinter ist nicht installiert."
    echo "Bitte Python mit tkinter verwenden (z. B. von python.org) oder 'brew install python-tk' ausführen."
    exit 1
fi

# Check for Command Line Developer Tools (needed for PyInstaller on macOS)
if ! command -v lipo &> /dev/null; then
    echo "Fehler: Command Line Developer Tools nicht gefunden."
    echo ""
    echo "Bitte installiere sie mit folgendem Befehl:"
    echo "  xcode-select --install"
    echo ""
    echo "Nach der Installation terminal schließen und dieses Script erneut ausführen."
    exit 1
fi

# Install dependencies if needed
python3 -m pip install --user customtkinter pyinstaller

# Build macOS app
python3 -m PyInstaller --onefile --windowed --name EngineCleaner --collect-all customtkinter Main.py

echo ""
echo "Fertig! Die macOS-App liegt unter: dist/EngineCleaner.app"

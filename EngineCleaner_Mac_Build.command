#!/bin/bash

# Engine DJ Dead Track Cleaner - macOS Installer Builder
# Doppelklick auf diese Datei startet den gesamten Build-Prozess.

cd "$(dirname "$0")"

echo "=================================================="
echo " Engine DJ Dead Track Cleaner - macOS Build"
echo "=================================================="
echo ""

# Prüfe Python
if ! command -v python3 &> /dev/null; then
    osascript -e 'display dialog "Python 3 wurde nicht gefunden. Bitte installiere Python 3 von python.org und versuche es erneut." buttons {"OK"} default button "OK" with icon stop'
    exit 1
fi

# Prüfe tkinter
if ! python3 -c "import tkinter" 2>/dev/null; then
    osascript -e 'display dialog "tkinter fehlt. Bitte Python mit tkinter verwenden oder Homebrew python-tk installieren." buttons {"OK"} default button "OK" with icon stop'
    exit 1
fi

# Prüfe Command Line Developer Tools
if ! command -v lipo &> /dev/null; then
    osascript -e 'display dialog "Command Line Developer Tools nicht gefunden.\n\nBitte installiere sie mit folgendem Terminal-Befehl:\n\nxcode-select --install\n\nNach der Installation terminal schließen und dieses Script erneut ausführen." buttons {"OK"} default button "OK" with icon stop'
    exit 1
fi

# Baue App
if [ ! -f "build_mac.sh" ]; then
    osascript -e 'display dialog "build_mac.sh wurde nicht gefunden." buttons {"OK"} default button "OK" with icon stop'
    exit 1
fi

echo "Baue macOS-App..."
chmod +x build_mac.sh
./build_mac.sh

if [ ! -d "dist/EngineCleaner.app" ]; then
    osascript -e 'display dialog "Fehler: Die App wurde nicht erstellt. Siehe Terminal-Ausgabe." buttons {"OK"} default button "OK" with icon stop'
    exit 1
fi

# Erstelle DMG
echo ""
echo "Erstelle DMG-Installer..."
if [ ! -f "create_dmg.sh" ]; then
    osascript -e 'display dialog "create_dmg.sh wurde nicht gefunden." buttons {"OK"} default button "OK" with icon stop'
    exit 1
fi
chmod +x create_dmg.sh
./create_dmg.sh

if [ ! -f "installer/EngineCleaner-Installer.dmg" ]; then
    osascript -e 'display dialog "Fehler: Die DMG wurde nicht erstellt. Siehe Terminal-Ausgabe." buttons {"OK"} default button "OK" with icon stop'
    exit 1
fi

# Öffne den Installer-Ordner
open "$(pwd)/installer"

osascript -e 'display dialog "Fertig! Der Installer wurde erstellt:\n\ninstaller/EngineCleaner-Installer.dmg\n\nDer Ordner wurde geöffnet." buttons {"OK"} default button "OK" with icon note'

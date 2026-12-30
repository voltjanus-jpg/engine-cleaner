#!/bin/bash
set -e
cd "$(dirname "$0")"

INSTALLER_DIR="installer"
DMG_NAME="$INSTALLER_DIR/EngineCleaner-Installer.dmg"
STAGING_DIR="dmg_staging"
APP_PATH="dist/EngineCleaner.app"

# Build app if not present
if [ ! -d "$APP_PATH" ]; then
    echo "App nicht gefunden. Baue zuerst die macOS-App..."
    ./build_mac.sh
fi

if [ ! -d "$APP_PATH" ]; then
    echo "Fehler: $APP_PATH wurde nicht erstellt."
    exit 1
fi

# Ensure installer directory exists
mkdir -p "$INSTALLER_DIR"

# Clean up previous DMG
rm -f "$DMG_NAME"
rm -rf "$STAGING_DIR"
mkdir -p "$STAGING_DIR"

# Copy app and create Applications symlink
cp -R "$APP_PATH" "$STAGING_DIR/"
ln -s /Applications "$STAGING_DIR/Applications"

# Create DMG
echo "Erstelle DMG-Installer..."
hdiutil create \
    -volname "Engine DJ Dead Track Cleaner" \
    -srcfolder "$STAGING_DIR" \
    -ov \
    -format UDZO \
    "$DMG_NAME"

# Cleanup
rm -rf "$STAGING_DIR"

echo ""
echo "Fertig! Der Installer liegt unter: $DMG_NAME"
echo "Du kannst die DMG jetzt weitergeben oder selbst installieren."

# Open installer folder
open "$INSTALLER_DIR" 2>/dev/null || true

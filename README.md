# Engine DJ Dead Track Cleaner

Moderne grafische Benutzeroberfläche zum Bereinigen toter Tracks in der Engine-DJ-Datenbank.

[![Build Installers](https://github.com/DEIN-USERNAME/engine-cleaner/actions/workflows/build.yml/badge.svg)](https://github.com/DEIN-USERNAME/engine-cleaner/actions/workflows/build.yml)

## Beschreibung

Engine DJ Dead Track Cleaner ist ein Werkzeug für Windows und macOS, das deine Engine-DJ-Sammlung aufräumt. Es findet Tracks in der Datenbank, deren Audiodatei nicht mehr existiert (z. B. weil die Datei verschoben oder gelöscht wurde), und ermöglicht dir, diese Einträge sicher zu entfernen.

## Features

- Modernes Design mit `customtkinter` (automatische Hell/Dunkel-Anpassung)
- Automatische Erkennung der Engine Library
- Findet tote Tracks in der Engine-DJ-Datenbank
- Übersichtliche Tabelle mit ID, Künstler, Titel und Pfad
- Statistik-Karten für gefundene und ausgewählte Tracks
- Bestätigungsdialog vor jedem Löschvorgang
- Automatisches Backup der Datenbank vor dem Löschen
- Integrierte Hilfe (F1 oder Hilfe-Button)

## Screenshots

> *Platzhalter: Füge hier Screenshots der GUI ein.*

## Installation

### Windows

1. Lade den Installer `EngineCleanerSetup.exe` aus den [Releases](../../releases) herunter
2. Führe den Installer aus
3. Starte **Engine DJ Dead Track Cleaner** aus dem Startmenü oder vom Desktop

### macOS

1. Lade die Datei `EngineCleaner-Installer.dmg` aus den [Releases](../../releases) herunter
2. Öffne die DMG und ziehe **EngineCleaner.app** in den **Applications**-Ordner
3. Starte die App aus dem Applications-Ordner

> Beim ersten Start kann macOS eine Sicherheitswarnung anzeigen. Klicke mit der **rechten Maustaste** auf die App → **Öffnen**.

## Nutzung

1. **Ordner auswählen:** Wähle den Ordner, der deine `Engine Library` enthält (z. B. `Musik` oder ein externes Laufwerk). Du kannst auch direkt den Ordner `Engine Library` selbst auswählen.
2. **Scannen:** Klicke auf **Scannen**, um tote Tracks zu finden.
3. **Auswählen:** Klicke in der Tabelle auf die Tracks, die du löschen möchtest. Nutze **Alle auswählen** oder **Keine auswählen** für schnelle Aktionen.
4. **Löschen:** Klicke auf **Ausgewählte löschen** und bestätige im Dialog.
5. **Hilfe:** Drücke **F1** oder klicke auf **Hilfe**, um die Anleitung aufzurufen.

## Entwicklung

### Voraussetzungen

- Python 3.10 oder höher
- Git

### Setup

```bash
# Repository klonen
git clone https://github.com/DEIN-USERNAME/engine-cleaner.git
cd engine-cleaner

# Abhängigkeiten installieren
pip install -r requirements.txt
```

### Programm starten

```bash
python Main.py
```

### Build-Anleitung

#### Windows

```bat
build_windows_installer.bat
```

Erzeugt:
- `dist\EngineCleaner.exe`
- `installer\EngineCleanerSetup.exe`

#### macOS

```bash
chmod +x build_mac.sh create_dmg.sh
./create_dmg.sh
```

Erzeugt:
- `dist/EngineCleaner.app`
- `installer/EngineCleaner-Installer.dmg`

### GitHub Actions (automatischer Build)

Die Datei `.github/workflows/build.yml` baut automatisch Installer für Windows und macOS bei jedem Push auf den `main`-Branch.

1. Lege ein Repository auf GitHub an
2. Lade die Dateien hoch
3. GitHub Actions startet automatisch
4. Unter **Actions → Build Installers** kannst du die fertigen Installer herunterladen

## Projektstruktur

```
.
├── Main.py                    # Hauptprogramm (GUI)
├── requirements.txt           # Python-Abhängigkeiten
├── LICENSE                    # MIT License
├── README.md                  # Diese Datei
├── .gitignore                 # Git-Ignorierdatei
├── build_win.bat              # Windows EXE Build
├── build_windows_installer.bat # Windows Installer Build
├── build_mac.sh               # macOS App Build
├── create_dmg.sh              # macOS DMG Installer
├── EngineCleaner_Mac_Build.command # macOS Build ohne Terminal
├── installer.iss              # Inno Setup Script (Windows)
└── .github/
    └── workflows/
        └── build.yml          # GitHub Actions Workflow
```

## Hinweis

Das Programm löscht **nur Einträge** aus der Engine-DJ-Datenbank. Die eigentlichen Audiodateien werden nicht angefasst. Ein Backup der Datenbank wird vor jedem Löschvorgang automatisch erstellt.

## Lizenz

Dieses Projekt steht unter der [MIT License](LICENSE).

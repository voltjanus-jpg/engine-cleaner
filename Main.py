import os
import shutil
import sqlite3
import threading
import queue
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime

import customtkinter as ctk

# --- KONFIGURATION ---
DEFAULT_BASE_DIR = os.path.join(os.path.expanduser("~"), "Music")
ENGINE_LIBRARY_DIR = "Engine Library"
DB_REL_PATH = os.path.join("Database2", "m.db")
APP_VERSION = "1.0.0"

# Modernes Erscheinungsbild
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


def find_engine_library(base_dir):
    """Sucht die Engine Library im angegebenen Ordner oder erkennt sie, wenn der Ordner selbst die Engine Library ist."""
    base_dir = os.path.normpath(base_dir)

    # Fall 1: Der ausgewählte Ordner ist bereits die Engine Library
    if os.path.basename(base_dir) == ENGINE_LIBRARY_DIR:
        if os.path.isfile(os.path.join(base_dir, DB_REL_PATH)):
            return base_dir

    # Fall 2: Der ausgewählte Ordner enthält eine Engine Library
    engine_lib = os.path.join(base_dir, ENGINE_LIBRARY_DIR)
    if os.path.isdir(engine_lib) and os.path.isfile(os.path.join(engine_lib, DB_REL_PATH)):
        return engine_lib

    return None


def get_db_path(engine_lib):
    """Gibt den Pfad zur Engine-DJ-Datenbank zurück."""
    return os.path.join(engine_lib, DB_REL_PATH)


def get_playlists(db_path):
    """Liest alle Playlists aus der Datenbank."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Verschiedene mögliche Tabellennamen prüfen
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]

    playlists = []

    # Versuche verschiedene Tabellennamen
    for table_name in ["Playlist", "Playlists", "playlist", "playlists"]:
        if table_name in tables:
            try:
                cursor.execute(f"SELECT * FROM {table_name} LIMIT 1")
                columns = [desc[0] for desc in cursor.description]

                # Suche nach id und name oder ähnlichen Spalten
                id_col = None
                name_col = None
                for col in columns:
                    col_lower = col.lower()
                    if "id" in col_lower and id_col is None:
                        id_col = col
                    if "name" in col_lower or "title" in col_lower:
                        name_col = col

                if id_col and name_col:
                    cursor.execute(f"SELECT {id_col}, {name_col} FROM {table_name} ORDER BY {name_col}")
                    playlists = cursor.fetchall()
                    break
            except Exception as e:
                pass

    conn.close()
    return [{"id": pid, "name": name or f"Playlist {pid}"} for pid, name in playlists]


def find_dead_tracks(engine_lib, db_path, playlist_ids=None):
    """Findet alle Tracks in der Datenbank, deren Datei nicht mehr existiert.
    Wenn playlist_ids angegeben ist, nur Tracks aus diesen Playlists prüfen."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Track-Tabelle Spalten dynamisch finden
    cursor.execute("SELECT * FROM Track LIMIT 1")
    track_columns = [desc[0] for desc in cursor.description]

    track_id_col = None
    title_col = None
    artist_col = None
    path_col = None

    for col in track_columns:
        col_lower = col.lower()
        if "id" in col_lower and track_id_col is None:
            track_id_col = col
        if "title" in col_lower and title_col is None:
            title_col = col
        if "artist" in col_lower and artist_col is None:
            artist_col = col
        if "path" in col_lower and path_col is None:
            path_col = col

    if not all([track_id_col, title_col, artist_col, path_col]):
        conn.close()
        return [], 0

    if playlist_ids:
        # Tabellenstruktur analysieren
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]

        # PlaylistEntity-Tabelle finden
        pe_table = None
        for table_name in ["PlaylistEntity", "Playlistentity", "playlistentity", "playlist_entity"]:
            if table_name in tables:
                pe_table = table_name
                break

        if not pe_table:
            conn.close()
            return [], 0

        # Spaltennamen in PlaylistEntity analysieren
        cursor.execute(f"SELECT * FROM {pe_table} LIMIT 1")
        pe_columns = [desc[0] for desc in cursor.description]

        # Spaltennamen finden
        pe_track_id_col = None
        pe_playlist_id_col = None
        for col in pe_columns:
            col_lower = col.lower()
            if "trackid" in col_lower or "track_id" in col_lower:
                pe_track_id_col = col
            if "playlistid" in col_lower or "playlist_id" in col_lower or "plid" in col_lower or "listid" in col_lower or "list_id" in col_lower:
                pe_playlist_id_col = col

        if not pe_track_id_col or not pe_playlist_id_col:
            conn.close()
            return [], 0

        # Tracks aus den Playlists holen (mit IN für mehrere IDs)
        placeholders = ",".join("?" for _ in playlist_ids)
        cursor.execute(
            f"SELECT DISTINCT t.{track_id_col}, t.{title_col}, t.{artist_col}, t.{path_col} FROM Track t "
            f"JOIN {pe_table} pe ON t.{track_id_col} = pe.{pe_track_id_col} "
            f"WHERE pe.{pe_playlist_id_col} IN ({placeholders})",
            playlist_ids
        )
        tracks = cursor.fetchall()
    else:
        # Alle Tracks
        cursor.execute(f"SELECT {track_id_col}, {title_col}, {artist_col}, {path_col} FROM Track")
        tracks = cursor.fetchall()

    total_tracks = len(tracks)
    dead_tracks = []
    root_dir = os.path.dirname(engine_lib)

    for track_id, title, artist, rel_path in tracks:
        if not rel_path:
            continue

        # ID sicherheitshalber zu String konvertieren
        track_id_str = str(track_id) if track_id is not None else "unknown"

        # Relativen Pfad aus Engine DJ in lokalen Systempfad umwandeln
        full_path = os.path.normpath(os.path.join(engine_lib, rel_path))

        # Falls der Pfad relativ zum übergeordneten Ordner gespeichert ist:
        if not os.path.exists(full_path):
            alt_path = os.path.normpath(os.path.join(root_dir, rel_path))
            if os.path.exists(alt_path):
                continue

            dead_tracks.append({
                "id": track_id_str,
                "title": str(title) if title else "",
                "artist": str(artist) if artist else "",
                "path": str(rel_path) if rel_path else "",
            })

    conn.close()
    return dead_tracks, total_tracks


def delete_dead_tracks(db_path, track_ids):
    """Erstellt ein Backup und löscht die angegebenen Tracks aus Playlists und Track-Tabelle."""
    if not track_ids:
        return 0

    backup_path = (
        f"{db_path}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    )
    shutil.copy2(db_path, backup_path)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # IDs zu Integers konvertieren für die Datenbank
    track_ids_int = [int(tid) for tid in track_ids]

    # Track-Tabelle Spalten dynamisch finden
    cursor.execute("SELECT * FROM Track LIMIT 1")
    track_columns = [desc[0] for desc in cursor.description]

    track_id_col = "id"  # Default
    for col in track_columns:
        col_lower = col.lower()
        if "id" in col_lower:
            track_id_col = col
            break

    # PlaylistEntity-Tabelle und Spalten dynamisch finden
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]

    pe_table = None
    for table_name in ["PlaylistEntity", "Playlistentity", "playlistentity", "playlist_entity"]:
        if table_name in tables:
            pe_table = table_name
            break

    pe_track_id_col = "trackId"  # Default
    if pe_table:
        cursor.execute(f"SELECT * FROM {pe_table} LIMIT 1")
        pe_columns = [desc[0] for desc in cursor.description]
        for col in pe_columns:
            col_lower = col.lower()
            if "trackid" in col_lower or "track_id" in col_lower:
                pe_track_id_col = col
                break
    if pe_table:
        cursor.execute(f"SELECT * FROM {pe_table} LIMIT 1")
        pe_columns = [desc[0] for desc in cursor.description]
        for col in pe_columns:
            col_lower = col.lower()
            if "trackid" in col_lower or "track_id" in col_lower:
                pe_track_id_col = col
                break

    # In Batches löschen (SQLite hat ein Limit für Platzhalter)
    batch_size = 500
    total_deleted = 0

    for i in range(0, len(track_ids_int), batch_size):
        batch = track_ids_int[i:i + batch_size]
        placeholders = ",".join("?" for _ in batch)

        # Zuerst aus allen Playlists entfernen, damit keine Geister-Einträge bleiben
        if pe_table:
            cursor.execute(
                f"DELETE FROM {pe_table} WHERE {pe_track_id_col} IN ({placeholders})",
                batch,
            )

        # Danach aus der Haupt-Track-Tabelle löschen
        cursor.execute(
            f"DELETE FROM Track WHERE {track_id_col} IN ({placeholders})", batch
        )

        total_deleted += len(batch)

    conn.commit()
    conn.close()
    return total_deleted


class EngineCleanerApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"Engine DJ Dead Track Cleaner v{APP_VERSION}")
        self.root.geometry("1100x750")
        self.root.minsize(850, 600)

        self.base_dir = tk.StringVar(value=DEFAULT_BASE_DIR)
        self.db_path = None
        self.dead_tracks = []
        self.tracks_by_id = {}
        self.scan_queue = queue.Queue()
        self.scanning = False
        self.playlists = []
        self.selected_playlists = set()  # Set of selected playlist IDs
        self.selected_track_ids = set()  # Set of selected track IDs (persistent across playlist changes)
        self.playlist_track_data = {}  # Maps playlist ID to list of track data
        self.playlist_arrow_buttons = {}  # Maps playlist ID to arrow button widget
        self.playlist_treeviews = {}  # Maps playlist ID to treeview widget
        self.playlist_expanded = {}  # Maps playlist ID to expanded state
        self.total_tracks_count = 0
        self._syncing = False  # Flag to prevent recursive sync loops

        self._configure_treeview_style()
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # Theme-Updates bei Änderung
        self.root.bind("<<ThemeChanged>>", self._update_theme)

    def _configure_treeview_style(self):
        """Passt das ttk.Treeview-Design an das customtkinter-Theme an."""
        style = ttk.Style()
        style.theme_use("clam")

        # Farben je nach Erscheinungsbild
        if ctk.get_appearance_mode() == "Dark":
            bg = "#2b2b2b"
            fg = "#ffffff"
            heading_bg = "#3b3b3b"
            heading_fg = "#ffffff"
            select_bg = "#1f6aa5"
            select_fg = "#ffffff"
            field_bg = "#2b2b2b"
        else:
            bg = "#ffffff"
            fg = "#000000"
            heading_bg = "#f0f0f0"
            heading_fg = "#000000"
            select_bg = "#1f6aa5"
            select_fg = "#ffffff"
            field_bg = "#ffffff"

        style.configure(
            "Treeview",
            background=bg,
            foreground=fg,
            fieldbackground=field_bg,
            borderwidth=0,
            rowheight=28,
        )
        style.configure(
            "Treeview.Heading",
            background=heading_bg,
            foreground=heading_fg,
            borderwidth=0,
            font=("Segoe UI", 10, "bold"),
        )
        style.map(
            "Treeview",
            background=[("selected", select_bg)],
            foreground=[("selected", select_fg)],
        )
        style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    def _update_theme(self, event=None):
        """Aktualisiert das Treeview-Design wenn sich das Theme ändert."""
        self._configure_treeview_style()

    def _build_ui(self):
        # --- Hauptcontainer ---
        main_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        # --- Kopfbereich ---
        self._build_header(main_frame)

        # --- Ordner-Auswahl ---
        self._build_folder_section(main_frame)

        # --- Statistik-Karten ---
        self._build_stats_section(main_frame)

        # --- Aktionsleiste ---
        self._build_action_bar(main_frame)

        # --- Track-Tabelle ---
        self._build_tree_section(main_frame)

        # --- Statusleiste ---
        self._build_status_bar(main_frame)

    def _build_header(self, parent):
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.pack(fill=tk.X, pady=(0, 15))

        title_frame = ctk.CTkFrame(header, fg_color="transparent")
        title_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)

        ctk.CTkLabel(
            title_frame,
            text="♪ Engine DJ Dead Track Cleaner",
            font=ctk.CTkFont(size=26, weight="bold"),
        ).pack(anchor=tk.W)

        ctk.CTkLabel(
            title_frame,
            text="Bereinige tote Tracks aus deiner Engine-DJ-Datenbank",
            font=ctk.CTkFont(size=13),
            text_color="gray",
        ).pack(anchor=tk.W, pady=(2, 0))

        ctk.CTkButton(
            header,
            text="Einstellungen",
            width=110,
            height=32,
            corner_radius=8,
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            command=self.open_settings,
        ).pack(side=tk.RIGHT)

    def _build_folder_section(self, parent):
        card = ctk.CTkFrame(parent, corner_radius=12)
        card.pack(fill=tk.X, pady=(0, 15))

        ctk.CTkLabel(
            card,
            text="Musik-/Laufwerksordner",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor=tk.W, padx=15, pady=(12, 5))

        row1 = ctk.CTkFrame(card, fg_color="transparent")
        row1.pack(fill=tk.X, padx=15, pady=(0, 8))

        self.path_entry = ctk.CTkEntry(
            row1,
            textvariable=self.base_dir,
            placeholder_text="z. B. C:\\Users\\Name\\Music",
            height=36,
        )
        self.path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

        ctk.CTkButton(
            row1,
            text="Durchsuchen",
            width=120,
            height=36,
            corner_radius=8,
            command=self.browse_folder,
        ).pack(side=tk.LEFT)

        # Playlist-Auswahl mit Kontrollkästchen und Pfeil-Buttons
        ctk.CTkLabel(
            card,
            text="Playlists (optional)",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor=tk.W, padx=15, pady=(5, 5))

        row2 = ctk.CTkFrame(card, fg_color="transparent")
        row2.pack(fill=tk.X, padx=15, pady=(0, 15))

        # Container für Playlist-Kontrollkästchen
        self.playlist_container = ctk.CTkScrollableFrame(row2, height=120, fg_color="transparent")
        self.playlist_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))

        # Playlist-Kontrollkästchen und Pfeil-Buttons werden dynamisch hinzugefügt
        self.playlist_checkboxes = {}  # Maps playlist ID to checkbox widget
        self.playlist_arrow_buttons = {}  # Maps playlist ID to arrow button widget

        # Buttons für Playlist-Auswahl
        btn_frame = ctk.CTkFrame(row2, fg_color="transparent")
        btn_frame.pack(side=tk.LEFT)

        ctk.CTkButton(
            btn_frame,
            text="Alle",
            width=70,
            height=30,
            corner_radius=6,
            command=self.select_all_playlists,
        ).pack(pady=(0, 5))

        ctk.CTkButton(
            btn_frame,
            text="Keine",
            width=70,
            height=30,
            corner_radius=6,
            command=self.deselect_all_playlists,
        ).pack(pady=(0, 5))

        ctk.CTkButton(
            btn_frame,
            text="Auswahl\nladen",
            width=70,
            height=50,
            corner_radius=6,
            fg_color="#1f6aa5",
            hover_color="#1558a5",
            command=self.load_selected_playlist_tracks,
        ).pack(pady=(0, 5))

    def _build_stats_section(self, parent):
        stats_frame = ctk.CTkFrame(parent, fg_color="transparent")
        stats_frame.pack(fill=tk.X, pady=(0, 15))

        # Karte 1: Gefundene tote Tracks / Gesamt
        card1 = ctk.CTkFrame(stats_frame, corner_radius=12)
        card1.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))

        ctk.CTkLabel(
            card1,
            text="Tote Tracks",
            font=ctk.CTkFont(size=12),
            text_color="gray",
        ).pack(anchor=tk.W, padx=15, pady=(10, 0))

        self.found_count_label = ctk.CTkLabel(
            card1,
            text="0",
            font=ctk.CTkFont(size=32, weight="bold"),
        )
        self.found_count_label.pack(anchor=tk.W, padx=15, pady=(0, 5))

        self.total_ratio_label = ctk.CTkLabel(
            card1,
            text="von 0 gesamt",
            font=ctk.CTkFont(size=11),
            text_color="gray",
        )
        self.total_ratio_label.pack(anchor=tk.W, padx=15, pady=(0, 10))

        # Karte 2: Ausgewählte Tracks
        card2 = ctk.CTkFrame(stats_frame, corner_radius=12)
        card2.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0))

        ctk.CTkLabel(
            card2,
            text="Ausgewählte Tracks",
            font=ctk.CTkFont(size=12),
            text_color="gray",
        ).pack(anchor=tk.W, padx=15, pady=(10, 0))

        self.selected_count_label = ctk.CTkLabel(
            card2,
            text="0",
            font=ctk.CTkFont(size=32, weight="bold"),
        )
        self.selected_count_label.pack(anchor=tk.W, padx=15, pady=(0, 10))

    def _build_action_bar(self, parent):
        action_frame = ctk.CTkFrame(parent, fg_color="transparent")
        action_frame.pack(fill=tk.X, pady=(0, 15))

        self.scan_btn = ctk.CTkButton(
            action_frame,
            text="Scannen",
            width=140,
            height=40,
            corner_radius=10,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.start_scan,
        )
        self.scan_btn.pack(side=tk.LEFT)

        ctk.CTkButton(
            action_frame,
            text="Alle auswählen",
            width=130,
            height=40,
            corner_radius=10,
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            command=self.select_all,
        ).pack(side=tk.LEFT, padx=(10, 0))

        ctk.CTkButton(
            action_frame,
            text="Keine auswählen",
            width=130,
            height=40,
            corner_radius=10,
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            command=self.select_none,
        ).pack(side=tk.LEFT, padx=(10, 0))

        self.delete_btn = ctk.CTkButton(
            action_frame,
            text="Ausgewählte löschen",
            width=180,
            height=40,
            corner_radius=10,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#d32f2f",
            hover_color="#b71c1c",
            command=self.delete_selected,
            state=tk.DISABLED,
        )
        self.delete_btn.pack(side=tk.RIGHT)

    def _build_tree_section(self, parent):
        tree_frame = ctk.CTkFrame(parent, corner_radius=12)
        tree_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("id", "artist", "title", "path")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="extended")
        self.tree.heading("id", text="ID")
        self.tree.heading("artist", text="Künstler")
        self.tree.heading("title", text="Titel")
        self.tree.heading("path", text="Pfad")
        self.tree.column("id", width=60, anchor=tk.CENTER, stretch=False)
        self.tree.column("artist", width=200, anchor=tk.W)
        self.tree.column("title", width=250, anchor=tk.W)
        self.tree.column("path", width=400, anchor=tk.W)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Add selection change handler
        self.tree.bind("<<TreeviewSelect>>", self._update_selection_count)

    def _build_status_bar(self, parent):
        self.status_var = tk.StringVar(value="Bitte Ordner wählen und Scannen starten.")
        status_label = ctk.CTkLabel(
            parent,
            textvariable=self.status_var,
            font=ctk.CTkFont(size=12),
            text_color="gray",
            anchor=tk.W,
        )
        status_label.pack(fill=tk.X, pady=(10, 0))

    def browse_folder(self):
        folder = filedialog.askdirectory(initialdir=self.base_dir.get())
        if folder:
            self.base_dir.set(folder)

    def select_all_playlists(self):
        """Alle Playlists auswählen."""
        for pid, checkbox in self.playlist_checkboxes.items():
            checkbox.select()
            self.selected_playlists.add(pid)

    def deselect_all_playlists(self):
        """Keine Playlists auswählen und alle Treeviews einklappen."""
        for pid, checkbox in self.playlist_checkboxes.items():
            checkbox.deselect()
        self.selected_playlists.clear()
        
        # Collapse all treeviews
        for pid, treeview in self.playlist_treeviews.items():
            if treeview.winfo_ismapped():
                treeview.pack_forget()
            self.playlist_expanded[pid] = False
            arrow_btn = self.playlist_arrow_buttons.get(pid)
            if arrow_btn:
                arrow_btn.configure(text="▼")

    def toggle_playlist_selection(self, playlist_id):
        """Wird aufgerufen, wenn eine Playlist Checkbox geändert wird."""
        checkbox = self.playlist_checkboxes.get(playlist_id)
        if checkbox:
            # Restore original playlist name
            playlist_name = None
            for playlist in self.playlists:
                if playlist["id"] == playlist_id:
                    playlist_name = playlist["name"]
                    break
            if playlist_name:
                checkbox.configure(text=playlist_name)

            if checkbox.get():
                self.selected_playlists.add(playlist_id)
                # If treeview is open, select all tracks
                treeview = self.playlist_treeviews.get(playlist_id)
                if treeview and treeview.winfo_ismapped():
                    self._syncing = True
                    try:
                        treeview.selection_set(treeview.get_children())
                        self._update_selection_count_from_playlists()
                        self._sync_playlist_selection_to_main_tree()
                    finally:
                        self._syncing = False
            else:
                self.selected_playlists.discard(playlist_id)
                # If treeview is open, deselect all tracks
                treeview = self.playlist_treeviews.get(playlist_id)
                if treeview and treeview.winfo_ismapped():
                    self._syncing = True
                    try:
                        treeview.selection_remove(treeview.get_children())
                        self._update_selection_count_from_playlists()
                        self._sync_playlist_selection_to_main_tree()
                    finally:
                        self._syncing = False

    def show_playlist_tracks_tree(self, playlist_id):
        """Zeigt die Tracks einer Playlist direkt unter der Playlist an (aufklappbar)."""
        tracks = self.playlist_track_data.get(playlist_id, [])
        if not tracks:
            messagebox.showinfo("Hinweis", "Keine Tracks in dieser Playlist.")
            return

        # Get the arrow button widget and its parent frame
        arrow_btn = self.playlist_arrow_buttons.get(playlist_id)
        if not arrow_btn:
            return

        # Check if treeview already exists for this playlist
        if playlist_id in self.playlist_treeviews:
            # Toggle visibility
            treeview = self.playlist_treeviews[playlist_id]
            if treeview.winfo_ismapped():
                # Collapse
                treeview.pack_forget()
                self.playlist_expanded[playlist_id] = False
                arrow_btn.configure(text="▼")
            else:
                # Expand - close all other treeviews first
                self._close_all_playlist_treeviews()
                treeview.pack(fill=tk.X, pady=(2, 5))
                self.playlist_expanded[playlist_id] = True
                arrow_btn.configure(text="▲")
            return

        # Find the playlist frame
        playlist_frame = arrow_btn.master

        # Create treeview
        if ctk.get_appearance_mode() == "Dark":
            bg = "#2b2b2b"
            fg = "#ffffff"
        else:
            bg = "#ffffff"
            fg = "#000000"

        # Limit height to reasonable number of rows (max 10)
        tree_height = min(10, len(tracks))
        treeview = ttk.Treeview(playlist_frame, columns=("id", "artist", "title"), show="headings", selectmode="extended", height=tree_height)
        treeview.heading("id", text="ID")
        treeview.heading("artist", text="Künstler")
        treeview.heading("title", text="Titel")
        treeview.column("id", width=50)
        treeview.column("artist", width=150)
        treeview.column("title", width=200)

        # Style
        tree_style = ttk.Style()
        tree_style.theme_use("clam")
        tree_style.configure("Treeview", background=bg, foreground=fg, fieldbackground=bg)
        tree_style.map("Treeview", background=[("selected", "#1f6aa5")], foreground=[("selected", "#ffffff")])

        # Populate tracks
        for track in tracks:
            track_id_str = str(track["id"])
            track_title = track["title"] or ""
            track_artist = track["artist"] or ""
            treeview.insert("", tk.END, values=(track_id_str, track_artist, track_title))

        # Sync selection with checkbox state
        checkbox = self.playlist_checkboxes.get(playlist_id)
        if checkbox and checkbox.get():
            # If checkbox is checked, select all tracks
            treeview.selection_set(treeview.get_children())
        else:
            # Sync with main tree selection (without triggering recursion)
            self._syncing = True
            try:
                self._sync_main_tree_selection_to_playlists()
            finally:
                self._syncing = False

        # Bind selection
        treeview.bind("<<TreeviewSelect>>", lambda e, pid=playlist_id: self.on_playlist_tree_select(e, pid))

        # Update selection counter after binding
        self._update_selection_count_from_playlists()

        # Bind click outside to close treeview
        treeview.bind("<Button-1>", lambda e, pid=playlist_id: self.on_treeview_click(e, pid))

        # Store and pack
        self.playlist_treeviews[playlist_id] = treeview
        self.playlist_expanded[playlist_id] = True
        treeview.pack(fill=tk.X, pady=(2, 5))

        # Update arrow button
        arrow_btn.configure(text="▲")

    def on_playlist_tree_select(self, event, playlist_id):
        """Wird aufgerufen, wenn die Auswahl in einer Playlist-Treeview geändert wird."""
        # Prevent recursive sync
        if self._syncing:
            return

        self._syncing = True
        try:
            # Update playlist checkbox state based on track selection
            self._update_playlist_checkbox_state(playlist_id)

            # Sync selection with main tree
            self._sync_playlist_selection_to_main_tree()

            # Update selected tracks counter from all playlist treeviews
            self._update_selection_count_from_playlists()
        finally:
            self._syncing = False

    def on_treeview_click(self, event, playlist_id):
        """Wird aufgerufen, wenn auf die Treeview geklickt wird."""
        # This method can be used to handle click events if needed
        pass

    def _close_all_playlist_treeviews(self):
        """Schließt alle aufklappbaren Playlist-Treeviews."""
        for pid, treeview in self.playlist_treeviews.items():
            if treeview.winfo_ismapped():
                treeview.pack_forget()
                self.playlist_expanded[pid] = False
                arrow_btn = self.playlist_arrow_buttons.get(pid)
                if arrow_btn:
                    arrow_btn.configure(text="▼")
        # Reset selection counter when all are closed
        self.selected_count_label.configure(text="0")

    def _update_playlist_checkbox_state(self, playlist_id):
        """Aktualisiert den Status der Playlist-Checkbox basierend auf der Track-Auswahl."""
        treeview = self.playlist_treeviews.get(playlist_id)
        checkbox = self.playlist_checkboxes.get(playlist_id)
        if not treeview or not checkbox:
            return

        # Get all items and selected items
        all_items = treeview.get_children()
        selected_items = treeview.selection()

        total_count = len(all_items)
        selected_count = len(selected_items)

        # Get original playlist name
        playlist_name = None
        for playlist in self.playlists:
            if playlist["id"] == playlist_id:
                playlist_name = playlist["name"]
                break

        if selected_count == 0:
            # Nothing selected - deselect
            checkbox.deselect()
            self.selected_playlists.discard(playlist_id)
            if playlist_name:
                checkbox.configure(text=playlist_name)
        elif selected_count == total_count:
            # All selected - select
            checkbox.select()
            self.selected_playlists.add(playlist_id)
            if playlist_name:
                checkbox.configure(text=playlist_name)
        else:
            # Partial selection - deselect and show indicator
            checkbox.deselect()
            self.selected_playlists.discard(playlist_id)
            if playlist_name:
                checkbox.configure(text=f"- {playlist_name}")

    def _update_selection_count_from_playlists(self):
        """Zählt alle ausgewählten Tracks aus allen Playlist-Treeviews und aktualisiert den Zähler."""
        total_selected = 0
        for pid, treeview in self.playlist_treeviews.items():
            if treeview.winfo_ismapped():
                selected = treeview.selection()
                total_selected += len(selected)

        self.selected_count_label.configure(text=str(total_selected))

    def _sync_playlist_selection_to_main_tree(self):
        """Synchronisiert die Auswahl aus Playlist-Treeviews zur Haupttabelle."""
        # Get all selected track IDs from all playlist treeviews
        selected_track_ids = set()
        for pid, treeview in self.playlist_treeviews.items():
            if treeview.winfo_ismapped():
                selected = treeview.selection()
                for item in selected:
                    values = treeview.item(item, "values")
                    if values[0]:
                        selected_track_ids.add(values[0])

        # Update main tree selection
        # First, deselect all in main tree
        self.tree.selection_remove(self.tree.selection())

        # Then, select matching tracks
        for track_id in selected_track_ids:
            if track_id in self.tracks_by_id:
                self.tree.selection_add(track_id)

        # Update persistent selection set
        self.selected_track_ids = set(self.tree.selection())

        # Update main tree selection count
        self.selected_count_label.configure(text=str(len(self.tree.selection())))

    def _sync_main_tree_selection_to_playlists(self):
        """Synchronisiert die Auswahl aus der Haupttabelle zu Playlist-Treeviews."""
        # Prevent recursive sync
        if self._syncing:
            return

        self._syncing = True
        try:
            # Get selected track IDs from main tree
            selected_track_ids = set(self.tree.selection())

            # Update each playlist treeview
            for pid, treeview in self.playlist_treeviews.items():
                if treeview.winfo_ismapped():
                    # Deselect all first
                    treeview.selection_remove(treeview.get_children())

                    # Select matching tracks
                    all_items = treeview.get_children()
                    for item in all_items:
                        values = treeview.item(item, "values")
                        if values and len(values) > 0 and values[0] in selected_track_ids:
                            treeview.selection_add(item)

                    # Update checkbox state
                    self._update_playlist_checkbox_state(pid)

            # Update selection counter from playlists
            self._update_selection_count_from_playlists()
        finally:
            self._syncing = False

    def load_selected_playlist_tracks(self):
        """Lädt die ausgewählten Tracks aus allen aufklappbaren Playlists in die Haupttabelle."""
        track_ids = []
        for pid, treeview in self.playlist_treeviews.items():
            if treeview.winfo_ismapped():
                selected = treeview.selection()
                for item in selected:
                    values = treeview.item(item, "values")
                    if values[0]:
                        track_ids.append(values[0])

        if not track_ids:
            messagebox.showinfo("Hinweis", "Bitte wähle mindestens einen Track aus den aufklappbaren Playlists aus.")
            return

        # Populate main tree with selected tracks
        self.dead_tracks = [self.tracks_by_id.get(tid) for tid in track_ids if tid in self.tracks_by_id]
        self._populate_tree(self.dead_tracks)
        """Scanne nur die Tracks aus den ausgewählten Playlists."""
        if not self.selected_playlists:
            messagebox.showinfo("Hinweis", "Bitte wähle mindestens eine Playlist aus.")
            return

        # Use selected playlist IDs to scan
        playlist_ids = list(self.selected_playlists)
        engine_lib = self.find_engine_library(self.base_dir.get())
        if not engine_lib:
            messagebox.showerror("Fehler", "Engine Library nicht gefunden.")
            return

        db_path = self.get_db_path(engine_lib)
        if not db_path:
            messagebox.showerror("Fehler", "Datenbank nicht gefunden.")
            return

        self.db_path = db_path
        self.start_scan(playlist_ids=playlist_ids)

    def start_scan(self, playlist_ids=None):
        if self.scanning:
            return

        base_dir = self.base_dir.get().strip()
        if not base_dir or not os.path.isdir(base_dir):
            messagebox.showerror("Fehler", "Bitte einen gültigen Ordner auswählen.")
            return

        engine_lib = find_engine_library(base_dir)
        if engine_lib is None:
            self.status_var.set("Keine Engine Library gefunden.")
            self.found_count_label.configure(text="0")
            self.selected_count_label.configure(text="0")
            messagebox.showwarning(
                "Keine Engine Library",
                "In diesem Ordner wurde keine Engine Library gefunden.\n"
                "Bitte wähle den Ordner, der die Engine Library enthält\n"
                "(oder die Engine Library selbst)."
            )
            return

        db_path = get_db_path(engine_lib)

        # Playlists laden und Treeview bauen
        try:
            self.playlists = get_playlists(db_path)
            self.playlist_track_data = {}  # Clear previous data

            # Get columns for Track table
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM Track LIMIT 1")
            track_columns = [desc[0] for desc in cursor.description]

            track_id_col = None
            title_col = None
            artist_col = None
            for col in track_columns:
                col_lower = col.lower()
                if "id" in col_lower and track_id_col is None:
                    track_id_col = col
                if "title" in col_lower and title_col is None:
                    title_col = col
                if "artist" in col_lower and artist_col is None:
                    artist_col = col

            # Get PlaylistEntity columns
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            pe_table = None
            for table_name in ["PlaylistEntity", "Playlistentity", "playlistentity", "playlist_entity"]:
                if table_name in tables:
                    pe_table = table_name
                    break

            if pe_table:
                cursor.execute(f"SELECT * FROM {pe_table} LIMIT 1")
                pe_columns = [desc[0] for desc in cursor.description]
                pe_track_id_col = None
                pe_playlist_id_col = None
                for col in pe_columns:
                    col_lower = col.lower()
                    if "trackid" in col_lower or "track_id" in col_lower:
                        pe_track_id_col = col
                    if "playlistid" in col_lower or "playlist_id" in col_lower or "plid" in col_lower or "listid" in col_lower or "list_id" in col_lower:
                        pe_playlist_id_col = col

                # Fetch tracks for each playlist
                for playlist in self.playlists:
                    pid = playlist["id"]
                    cursor.execute(
                        f"SELECT t.{track_id_col}, t.{title_col}, t.{artist_col} FROM Track t "
                        f"JOIN {pe_table} pe ON t.{track_id_col} = pe.{pe_track_id_col} "
                        f"WHERE pe.{pe_playlist_id_col} = ?",
                        (pid,)
                    )
                    tracks = cursor.fetchall()
                    self.playlist_track_data[pid] = [
                        {"id": t[0], "title": t[1], "artist": t[2]} for t in tracks
                    ]

            conn.close()

            # Checkboxen und Pfeil-Buttons bauen
            for widget in self.playlist_container.winfo_children():
                widget.destroy()
            self.playlist_checkboxes.clear()
            self.playlist_arrow_buttons.clear()
            self.playlist_treeviews.clear()
            self.playlist_expanded.clear()

            for playlist in self.playlists:
                pid = playlist["id"]
                name = playlist["name"]

                # Frame für diese Playlist (Checkbox + Pfeil)
                playlist_frame = ctk.CTkFrame(self.playlist_container, fg_color="transparent")
                playlist_frame.pack(fill=tk.X, pady=2)

                # Pfeil-Button
                arrow_btn = ctk.CTkButton(
                    playlist_frame,
                    text="▼",
                    width=30,
                    height=25,
                    corner_radius=4,
                    font=ctk.CTkFont(size=12),
                    command=lambda p=pid: self.show_playlist_tracks_tree(p),
                )
                arrow_btn.pack(side=tk.LEFT, padx=(0, 5))
                self.playlist_arrow_buttons[pid] = arrow_btn

                # Checkbox
                checkbox = ctk.CTkCheckBox(
                    playlist_frame,
                    text=name,
                    command=lambda p=pid: self.toggle_playlist_selection(p),
                    onvalue=True,
                    offvalue=False,
                )
                checkbox.pack(side=tk.LEFT)
                self.playlist_checkboxes[pid] = checkbox

                # Selection wiederherstellen
                if pid in self.selected_playlists:
                    checkbox.select()
        except Exception as exc:
            print(f"Fehler beim Laden der Playlists: {exc}")
            self.playlists = []
            self.selected_playlists.clear()
            self.playlist_track_data = {}

        # Playlist-IDs ermitteln (falls nicht als Parameter übergeben)
        if playlist_ids is None:
            playlist_ids = list(self.selected_playlists) if self.selected_playlists else None

        self.scanning = True
        self.scan_btn.configure(state=tk.DISABLED)
        self.delete_btn.configure(state=tk.DISABLED)
        self.status_var.set("Scanne Datenbank...")
        self._clear_tree()
        self.found_count_label.configure(text="...")
        self.total_ratio_label.configure(text="von 0 gesamt")
        self.selected_count_label.configure(text="0")

        thread = threading.Thread(target=self._scan_worker, args=(engine_lib, db_path, playlist_ids), daemon=True)
        thread.start()
        self.root.after(100, self._poll_queue)

    def _scan_worker(self, engine_lib, db_path, playlist_ids):
        try:
            dead_tracks, total_tracks = find_dead_tracks(engine_lib, db_path, playlist_ids)
            self.scan_queue.put(("done", dead_tracks, db_path, total_tracks))
        except Exception as exc:
            self.scan_queue.put(("error", str(exc), None, 0))

    def _poll_queue(self):
        try:
            while True:
                msg_type, data, db_path, total_tracks = self.scan_queue.get_nowait()
                if msg_type == "done":
                    self._on_scan_done(data, db_path, total_tracks)
                elif msg_type == "error":
                    self._on_scan_error(data)
        except queue.Empty:
            pass

        if self.scanning:
            self.root.after(100, self._poll_queue)

    def _on_scan_done(self, dead_tracks, db_path, total_tracks):
        self.scanning = False
        self.scan_btn.configure(state=tk.NORMAL)
        self.db_path = db_path
        self.dead_tracks = dead_tracks
        self.total_tracks_count = total_tracks
        # tracks_by_id will be set in _populate_tree
        self._populate_tree(dead_tracks)

        count = len(dead_tracks)
        self.found_count_label.configure(text=str(count))
        self.total_ratio_label.configure(text=f"von {total_tracks} gesamt")
        if count == 0:
            self.status_var.set("Keine toten Tracks gefunden.")
            self.delete_btn.configure(state=tk.DISABLED)
        else:
            percentage = (count / total_tracks * 100) if total_tracks > 0 else 0
            self.status_var.set(f"{count} tote Tracks gefunden ({percentage:.1f}%). Bitte Auswahl treffen und löschen bestätigen.")
            self.delete_btn.configure(state=tk.NORMAL)

    def _on_scan_error(self, error_msg):
        self.scanning = False
        self.scan_btn.configure(state=tk.NORMAL)
        self.found_count_label.configure(text="0")
        self.total_ratio_label.configure(text="von 0 gesamt")
        self.selected_count_label.configure(text="0")
        self.status_var.set(f"Fehler beim Scannen: {error_msg}")
        messagebox.showerror("Fehler", f"Fehler beim Scannen der Datenbank:\n{error_msg}")

    def _clear_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.tracks_by_id = {}
        self.dead_tracks = []
        self.selected_count_label.configure(text="0")
        self.found_count_label.configure(text="0")
        self.total_ratio_label.configure(text="von 0 gesamt")

    def _populate_tree(self, tracks):
        self._clear_tree()
        self.tracks_by_id = {}  # Reset before populating

        # Bulk insert for better performance
        for track in tracks:
            track_id_str = str(track["id"])
            self.tracks_by_id[track_id_str] = track  # Direct mapping

        # Insert all at once if possible, or in batches
        batch_size = 100
        for i in range(0, len(tracks), batch_size):
            batch = tracks[i:i + batch_size]
            for track in batch:
                track_id_str = str(track["id"])
                self.tree.insert(
                    "",
                    tk.END,
                    iid=track_id_str,
                    values=(track_id_str, track["artist"], track["title"], track["path"]),
                )
            # Update UI occasionally to keep it responsive
            if i % 500 == 0:
                self.root.update_idletasks()

        # Restore selected tracks
        for track_id in self.selected_track_ids:
            if track_id in self.tracks_by_id:
                self.tree.selection_add(track_id)

        self._update_selection_count()

    def _update_selection_count(self, event=None):
        # Prevent recursive sync
        if self._syncing:
            return

        self._syncing = True
        try:
            selected = self.tree.selection()
            # Update persistent selection set
            self.selected_track_ids = set(selected)
            self.selected_count_label.configure(text=str(len(selected)))
            total = len(self.dead_tracks)
            if total == 0:
                self.status_var.set("Keine toten Tracks gefunden.")
            else:
                self.status_var.set(f"{len(selected)} von {total} toten Tracks ausgewählt.")

            # Sync selection to playlist treeviews (only if playlists are loaded)
            if self.playlist_treeviews:
                self._sync_main_tree_selection_to_playlists()
        finally:
            self._syncing = False

    def select_all(self):
        self._syncing = True
        try:
            items = self.tree.get_children()
            self.tree.selection_set(items)  # Bulk selection
            self._update_selection_count()
            # Sync to playlist treeviews
            self._sync_main_tree_selection_to_playlists()
        finally:
            self._syncing = False

    def select_none(self):
        self._syncing = True
        try:
            self.tree.selection_remove(self.tree.selection())  # Bulk deselect
            self._update_selection_count()
            # Sync to playlist treeviews
            self._sync_main_tree_selection_to_playlists()
        finally:
            self._syncing = False

    def delete_selected(self):
        selected_iids = self.tree.selection()
        if not selected_iids:
            messagebox.showinfo("Hinweis", "Bitte mindestens einen Track auswählen.")
            return

        selected_tracks = []
        missing_ids = []
        for iid in selected_iids:
            track = self.tracks_by_id.get(iid)
            if track:
                selected_tracks.append(track)
            else:
                missing_ids.append(iid)

        if not selected_tracks:
            error_msg = "Ausgewählte Tracks konnten nicht zugeordnet werden."
            if missing_ids:
                error_msg += f"\n\nFehlende IDs: {missing_ids}"
                error_msg += f"\nVerfügbare IDs: {list(self.tracks_by_id.keys())[:10]}"
            messagebox.showerror("Fehler", error_msg)
            return

        # Bestätigungsdialog mit Übersicht
        preview_lines = []
        for i, track in enumerate(selected_tracks[:30], 1):
            preview_lines.append(f"{i}. {track['artist']} - {track['title']}")
        if len(selected_tracks) > 30:
            preview_lines.append(f"... und {len(selected_tracks) - 30} weitere")

        preview_text = "\n".join(preview_lines)
        confirm = messagebox.askyesno(
            "Löschen bestätigen",
            f"Du bist dabei, {len(selected_tracks)} tote Tracks aus der Engine-DJ-Datenbank zu löschen.\n\n"
            f"{preview_text}\n\n"
            "Ein Backup der Datenbank wird automatisch erstellt.\n\n"
            "Wirklich löschen?"
        )

        if not confirm:
            return

        track_ids = [t["id"] for t in selected_tracks]
        try:
            deleted = delete_dead_tracks(self.db_path, track_ids)
            # Remove deleted IDs from selected set
            for tid in track_ids:
                self.selected_track_ids.discard(str(tid))
            messagebox.showinfo("Erfolg", f"{deleted} Tracks wurden erfolgreich gelöscht.\nEin Backup wurde erstellt.")
            # Nach dem Löschen neu scannen, um die Ansicht zu aktualisieren
            self.start_scan()
        except Exception as exc:
            messagebox.showerror("Fehler", f"Fehler beim Löschen:\n{exc}")

    def open_settings(self):
        settings_window = ctk.CTkToplevel(self.root)
        settings_window.title("Einstellungen")
        settings_window.geometry("450x350")
        settings_window.minsize(400, 300)
        settings_window.transient(self.root)
        settings_window.grab_set()

        # Header
        header = ctk.CTkFrame(settings_window, fg_color="transparent")
        header.pack(fill=tk.X, padx=20, pady=(20, 15))

        ctk.CTkLabel(
            header,
            text="Einstellungen",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(anchor=tk.W)

        ctk.CTkLabel(
            header,
            text=f"Engine DJ Dead Track Cleaner v{APP_VERSION}",
            font=ctk.CTkFont(size=12),
            text_color="gray",
        ).pack(anchor=tk.W, pady=(2, 0))

        # Scrollbarer Inhalt
        content = ctk.CTkScrollableFrame(settings_window, fg_color="transparent")
        content.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))

        # Theme-Auswahl
        theme_frame = ctk.CTkFrame(content, fg_color="transparent")
        theme_frame.pack(fill=tk.X, pady=(0, 15))

        ctk.CTkLabel(
            theme_frame,
            text="Design-Modus",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(anchor=tk.W, pady=(0, 10))

        current_mode = ctk.get_appearance_mode()

        # Option für Dark Mode
        dark_frame = ctk.CTkFrame(theme_frame, fg_color="transparent")
        dark_frame.pack(fill=tk.X, pady=(0, 5))

        self.dark_mode_var = tk.BooleanVar(value=(current_mode == "Dark"))

        ctk.CTkCheckBox(
            dark_frame,
            text="Dark Mode (dunkles Design)",
            variable=self.dark_mode_var,
            command=self.toggle_theme,
            checkbox_width=25,
            checkbox_height=25,
        ).pack(anchor=tk.W)

        ctk.CTkLabel(
            theme_frame,
            text="Dark Mode aktiviert ein dunkles Farbschema.\nLight Mode aktiviert ein helles Farbschema.",
            font=ctk.CTkFont(size=11),
            text_color="gray",
        ).pack(anchor=tk.W, pady=(5, 15))

        # Trennlinie
        ctk.CTkFrame(content, height=2, fg_color="gray20").pack(fill=tk.X, pady=(0, 15))

        # Hilfe-Button
        help_frame = ctk.CTkFrame(content, fg_color="transparent")
        help_frame.pack(fill=tk.X, pady=(0, 10))

        ctk.CTkButton(
            help_frame,
            text="Hilfe & Anleitung",
            height=40,
            corner_radius=8,
            command=self.open_help,
        ).pack(fill=tk.X)

        # Schließen-Button
        close_frame = ctk.CTkFrame(content, fg_color="transparent")
        close_frame.pack(fill=tk.X, pady=(10, 0))

        ctk.CTkButton(
            close_frame,
            text="Schließen",
            height=40,
            corner_radius=8,
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            command=settings_window.destroy,
        ).pack(fill=tk.X)

    def toggle_theme(self):
        """Wechselt zwischen Dark und Light Mode."""
        if self.dark_mode_var.get():
            ctk.set_appearance_mode("Dark")
        else:
            ctk.set_appearance_mode("Light")

    def open_help(self):
        help_window = ctk.CTkToplevel(self.root)
        help_window.title("Hilfe & Anleitung")
        help_window.geometry("650x550")
        help_window.minsize(500, 400)
        help_window.transient(self.root)
        help_window.grab_set()

        # Header
        header = ctk.CTkFrame(help_window, fg_color="transparent")
        header.pack(fill=tk.X, padx=20, pady=(20, 10))

        ctk.CTkLabel(
            header,
            text="Hilfe & Anleitung",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(anchor=tk.W)

        ctk.CTkLabel(
            header,
            text=f"Engine DJ Dead Track Cleaner v{APP_VERSION}",
            font=ctk.CTkFont(size=12),
            text_color="gray",
        ).pack(anchor=tk.W, pady=(2, 0))

        # Scrollbarer Inhalt
        content = ctk.CTkScrollableFrame(help_window, fg_color="transparent")
        content.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))

        help_text = """ANLEITUNG

1. Ordner auswählen
   Wähle den Ordner, der deine Engine Library enthält.
   Das ist meist dein Musikordner (z. B. C:\\Users\\Name\\Music)
   oder ein externes Laufwerk. Du kannst auch direkt den
   Ordner "Engine Library" selbst auswählen.

2. Scannen
   Klicke auf "Scannen". Das Programm durchsucht die
   Engine-DJ-Datenbank nach Tracks, deren Audiodatei
   nicht mehr existiert (z. B. weil die Datei verschoben
   oder gelöscht wurde).

3. Playlist-Auswahl (optional)
   Wähle eine bestimmte Playlist aus dem Dropdown,
   um nur deren Tracks zu prüfen. Wähle "Alle Playlists"
   für die vollständige Datenbank.

4. Auswahl treffen
   In der Tabelle siehst du alle gefundenen toten Tracks.
   Klicke auf die gewünschten Zeilen, um sie auszuwählen.
   Mit "Alle auswählen" oder "Keine auswählen" kannst du
   die Auswahl schnell anpassen.

5. Löschen
   Klicke auf "Ausgewählte löschen". Ein Bestätigungsdialog
   zeigt dir, welche Tracks gelöscht werden. Erst nach deiner
   Bestätigung werden die Einträge aus der Datenbank entfernt.

6. Einstellungen
   Klicke auf "Einstellungen" um zwischen Dark und Light Mode
   zu wechseln. Die Auswahl wird gespeichert.


HÄUFIGE FRAGEN

Was wird gelöscht?
   Nur die Datenbankeinträge in Engine DJ werden entfernt.
   Die eigentlichen Audiodateien bleiben unverändert.

Wird ein Backup erstellt?
   Ja. Vor jedem Löschvorgang wird automatisch ein Backup
   der Datenbank erstellt (z. B. m.db.backup_20251230_120000).

Was, wenn ich die Engine Library nicht finde?
   Stelle sicher, dass du den Ordner wählst, in dem sich
   der Unterordner "Engine Library" befindet. Oder wähle
   direkt den Ordner "Engine Library" aus.

Tastenkürzel
   Keine


FEHLERBEHEBUNG

„Keine Engine Library gefunden“
   Der gewählte Ordner enthält keine Engine Library.
   Wähle einen übergeordneten Ordner oder die Engine
   Library selbst.

„Fehler beim Scannen“
   Die Datenbank ist möglicherweise beschädigt oder wird
   gerade von Engine DJ verwendet. Schließe Engine DJ und
   versuche es erneut.

Tracks werden nicht gefunden
   Engine DJ speichert Dateipfade relativ. Wenn deine
   Musik auf einem anderen Laufwerk liegt, wähle dieses
   Laufwerk als Ordner aus.

Playlists werden nicht angezeigt
   Die Playlist-Datenbanktabelle kann leer sein oder die
   Datenbank ist beschädigt.


Über dieses Programm
Version: {version}
Das Programm ist Open Source und kann frei verwendet werden.
""".format(version=APP_VERSION)

        textbox = ctk.CTkTextbox(
            content,
            wrap="word",
            font=ctk.CTkFont(size=12),
            state="normal",
        )
        textbox.pack(fill=tk.BOTH, expand=True)
        textbox.insert("1.0", help_text)
        textbox.configure(state="disabled")

    def on_close(self):
        self.root.destroy()


def main():
    root = ctk.CTk()
    app = EngineCleanerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

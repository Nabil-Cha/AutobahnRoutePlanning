
import json
import math
import sqlite3
from contextlib import contextmanager
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "autobahn.db"


class SQLiteStorage:
    """Verwaltet Marker und Verkehrsmeldungen in SQLite."""

    def __init__(self, db_path=DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self):
        """Öffnet eine Datenbankverbindung und schließt sie wieder."""
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row

        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def init_db(self):
        """Erstellt die benötigten Tabellen, falls sie fehlen."""
        with self.connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS markers (
                    id INTEGER PRIMARY KEY,
                    name TEXT,
                    lat REAL NOT NULL,
                    lon REAL NOT NULL,
                    popup TEXT NOT NULL,
                    tooltip TEXT NOT NULL,
                    color TEXT NOT NULL
                )
            """)

            # Unterstützt auch ältere Marker-Tabellen.
            columns = {
                row["name"]
                for row in db.execute("PRAGMA table_info(markers)")
            }

            if "name" not in columns:
                db.execute(
                    "ALTER TABLE markers ADD COLUMN name TEXT"
                )

            db.execute("""
                CREATE TABLE IF NOT EXISTS traffic_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    external_id TEXT NOT NULL,
                    road TEXT NOT NULL,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL DEFAULT '',
                    subtitle TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '[]',
                    lat REAL NOT NULL,
                    lon REAL NOT NULL,
                    start_timestamp TEXT NOT NULL DEFAULT '',
                    UNIQUE(category, road, external_id)
                )
            """)

    @staticmethod
    def valid_coordinates(lat, lon):
        """Prüft, ob Koordinaten gültig sind."""
        try:
            lat = float(lat)
            lon = float(lon)
        except (TypeError, ValueError):
            return False

        return (
            math.isfinite(lat)
            and math.isfinite(lon)
            and -90 <= lat <= 90
            and -180 <= lon <= 180
        )

    def replace_markers(self, markers):
        """Ersetzt die gespeicherten Marker."""
        if not isinstance(markers, list):
            raise ValueError("Marker müssen eine Liste sein.")

        rows = []

        for marker in markers:
            if not isinstance(marker, dict):
                continue

            lat = marker.get("lat")
            lon = marker.get("lon")

            if not self.valid_coordinates(lat, lon):
                continue

            rows.append((
                marker.get("name"),
                float(lat),
                float(lon),
                str(marker.get("popup", "")),
                str(marker.get("tooltip", "")),
                str(marker.get("color", "red")),
            ))

        if markers and not rows:
            raise ValueError("Keine gültigen Marker vorhanden.")

        with self.connect() as db:
            db.execute("DELETE FROM markers")

            db.executemany("""
                INSERT INTO markers
                (name, lat, lon, popup, tooltip, color)
                VALUES (?, ?, ?, ?, ?, ?)
            """, rows)

        return len(rows)

    def get_markers(self):
        """Liest alle Marker aus der Datenbank."""
        with self.connect() as db:
            rows = db.execute("""
                SELECT name, lat, lon, popup, tooltip, color
                FROM markers
                ORDER BY id
            """).fetchall()

        return [dict(row) for row in rows]

    def replace_events(self, category, events):
        """Ersetzt Verkehrsmeldungen einer bestimmten Kategorie."""
        allowed_categories = {"warning", "closure", "roadwork"}

        if category not in allowed_categories:
            raise ValueError("Unbekannte Verkehrskategorie.")

        if not isinstance(events, list):
            raise ValueError("Verkehrsmeldungen müssen eine Liste sein.")

        rows_by_id = {}

        for event in events:
            if not isinstance(event, dict):
                raise ValueError("Ungültiges Meldungsformat.")

            lat = event.get("lat")
            lon = event.get("lon")

            if not self.valid_coordinates(lat, lon):
                raise ValueError("Ungültige Koordinaten.")

            external_id = str(event.get("external_id") or "")
            road = str(event.get("road") or "")

            if not external_id or not road:
                raise ValueError("Meldungs-ID oder Autobahn fehlt.")

            description = event.get("description") or []

            if isinstance(description, str):
                description = [description]

            rows_by_id[(road, external_id)] = (
                external_id,
                road,
                category,
                str(event.get("title") or ""),
                str(event.get("subtitle") or ""),
                json.dumps(description, ensure_ascii=False),
                float(lat),
                float(lon),
                str(event.get("start_timestamp") or ""),
            )

        rows = list(rows_by_id.values())

        # Löschen und Einfügen erfolgen in einer Transaktion.
        with self.connect() as db:
            db.execute(
                "DELETE FROM traffic_events WHERE category = ?",
                (category,)
            )

            db.executemany("""
                INSERT INTO traffic_events
                (
                    external_id, road, category, title,
                    subtitle, description, lat, lon,
                    start_timestamp
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, rows)

        return len(rows)

    def get_events(self, category):
        """Liest gespeicherte Meldungen einer Kategorie."""
        if category not in {"warning", "closure", "roadwork"}:
            raise ValueError("Unbekannte Verkehrskategorie.")

        with self.connect() as db:
            rows = db.execute("""
                SELECT
                    external_id, road, category, title,
                    subtitle, description, lat, lon,
                    start_timestamp
                FROM traffic_events
                WHERE category = ?
                ORDER BY road, external_id
            """, (category,)).fetchall()

        events = []

        for row in rows:
            event = dict(row)
            event["description"] = json.loads(
                event["description"]
            )
            events.append(event)

        return events

    def replace_warnings(self, warnings):
        return self.replace_events("warning", warnings)

    def get_warnings(self):
        return self.get_events("warning")


# Gemeinsame Datenbankinstanz
storage = SQLiteStorage()


# Kompatibilität mit dem bisherigen Projekt
def init_db():
    storage.init_db()


def get_markers():
    return storage.get_markers()


def replace_markers(markers):
    return storage.replace_markers(markers)


def replace_warnings(warnings):
    return storage.replace_warnings(warnings)


def get_warnings():
    return storage.get_warnings()


if __name__ == "__main__":
    # Nur zum erstmaligen Import der Beispielmarker.
    markers_file = PROJECT_ROOT / "markers.json"

    if markers_file.exists():
        with markers_file.open("r", encoding="utf-8") as file:
            markers = json.load(file)

        count = storage.replace_markers(markers)
        print(f"{count} Marker importiert.")

    print(f"Datenbank: {DB_PATH}")

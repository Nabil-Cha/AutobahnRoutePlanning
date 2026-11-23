import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "autobahn.db"
CATEGORIES = ("warning", "closure", "roadwork")


class SQLiteStorage:
    """Eine Datenbank für Marker, Warnungen, Sperrungen und Baustellen."""

    def __init__(self, db_path=DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def connect(self):
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def init_db(self):
        with closing(self.connect()) as db, db:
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
            existing = {row["name"] for row in db.execute("PRAGMA table_info(markers)")}
            if "name" not in existing:
                db.execute("ALTER TABLE markers ADD COLUMN name TEXT")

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
    def _event_row(category, event):
        if not isinstance(event, dict):
            raise ValueError("Ereignis muss ein Dictionary sein.")
        lat, lon = float(event["lat"]), float(event["lon"])
        if not (math.isfinite(lat) and -90 <= lat <= 90 and
                math.isfinite(lon) and -180 <= lon <= 180):
            raise ValueError("Ungültige Koordinaten.")
        external_id = str(event.get("external_id") or "").strip()
        road = str(event.get("road") or "").strip()
        if not external_id or not road:
            raise ValueError("Ereignis ohne ID oder Autobahn.")
        description = event.get("description") or []
        if isinstance(description, str):
            description = [description]
        return (
            external_id, road, category,
            str(event.get("title") or ""), str(event.get("subtitle") or ""),
            json.dumps(description, ensure_ascii=False, allow_nan=False),
            lat, lon, str(event.get("start_timestamp") or ""),
        )

    def replace_all_events(self, events_by_category):
        """Speichert alle Kategorien in einer einzigen SQLite-Transaktion."""
        if not isinstance(events_by_category, dict) or set(events_by_category) != set(CATEGORIES):
            raise ValueError("Es müssen warning, closure und roadwork übergeben werden.")

        prepared = {}
        for category in CATEGORIES:
            events = events_by_category[category]
            if not isinstance(events, list):
                raise ValueError(f"{category}: Es wird eine Liste erwartet.")
            # Doppelte API-Einträge für dieselbe Autobahn nur einmal speichern.
            rows = [self._event_row(category, event) for event in events]
            prepared[category] = list({(row[0], row[1]): row for row in rows}.values())

        with closing(self.connect()) as db, db:
            for category in CATEGORIES:
                db.execute("DELETE FROM traffic_events WHERE category = ?", (category,))
                db.executemany("""
                    INSERT INTO traffic_events
                    (external_id, road, category, title, subtitle, description,
                     lat, lon, start_timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, prepared[category])

        return {category: len(prepared[category]) for category in CATEGORIES}

    def replace_events(self, category, events):
        """Optional: einzelne Kategorie aktualisieren."""
        if category not in CATEGORIES:
            raise ValueError(f"Unbekannte Kategorie: {category}")
        if not isinstance(events, list):
            raise ValueError("Es wird eine Liste erwartet.")
        rows = [self._event_row(category, event) for event in events]
        rows = list({(row[0], row[1]): row for row in rows}.values())
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM traffic_events WHERE category = ?", (category,))
            db.executemany("""
                INSERT INTO traffic_events
                (external_id, road, category, title, subtitle, description,
                 lat, lon, start_timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, rows)
        return len(rows)

    def get_events(self, category=None, road=None):
        if category is not None and category not in CATEGORIES:
            raise ValueError(f"Unbekannte Kategorie: {category}")
        sql = "SELECT external_id, road, category, title, subtitle, description, lat, lon, start_timestamp FROM traffic_events WHERE 1=1"
        params = []
        if category:
            sql += " AND category = ?"
            params.append(category)
        if road:
            sql += " AND UPPER(road) = UPPER(?)"
            params.append(road)
        sql += " ORDER BY road, category, external_id"
        with closing(self.connect()) as db:
            rows = db.execute(sql, params).fetchall()
        result = []
        for row in rows:
            event = dict(row)
            event["description"] = json.loads(event["description"])
            result.append(event)
        return result

    def get_markers(self):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT name, lat, lon, popup, tooltip, color FROM markers ORDER BY id").fetchall()
        return [dict(row) for row in rows]

    def replace_markers(self, markers):
        if not isinstance(markers, list):
            raise ValueError("Marker müssen eine Liste sein.")
        rows = []
        for marker in markers:
            lat, lon = float(marker["lat"]), float(marker["lon"])
            if not (math.isfinite(lat) and -90 <= lat <= 90 and
                    math.isfinite(lon) and -180 <= lon <= 180):
                raise ValueError("Ungültige Markerkoordinaten.")
            rows.append((marker.get("name"), lat, lon, str(marker.get("popup") or ""),
                         str(marker.get("tooltip") or ""), str(marker.get("color") or "red")))
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM markers")
            db.executemany("INSERT INTO markers (name, lat, lon, popup, tooltip, color) VALUES (?, ?, ?, ?, ?, ?)", rows)
        return len(rows)

    def get_warnings(self, road=None):
        return self.get_events("warning", road=road)

    def get_closures(self, road=None):
        return self.get_events("closure", road=road)

    def get_roadworks(self, road=None):
        return self.get_events("roadwork", road=road)


storage = SQLiteStorage()

# Bestehende Imports der anderen Projektdateien bleiben gültig.
def init_db():
    storage.init_db()


def get_markers():
    return storage.get_markers()


def replace_markers(markers):
    return storage.replace_markers(markers)


def replace_events(category, events):
    return storage.replace_events(category, events)


def replace_all_events(events_by_category):
    return storage.replace_all_events(events_by_category)


def get_events(category=None, road=None):
    return storage.get_events(category=category, road=road)


def replace_warnings(events):
    return storage.replace_events("warning", events)


def get_warnings(road=None):
    return storage.get_warnings(road)

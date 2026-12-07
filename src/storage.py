"""SQLite storage for the current map markers and the history of API events."""

import json
import math
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from src.config import DB_PATH, MARKERS_SEED_PATH
from src.models import MapMarker


@dataclass(frozen=True, slots=True)
class SnapshotEvent:
    marker: MapMarker
    external_id: str | None
    subtitle: str
    description: str
    start_timestamp: str | None


@dataclass(frozen=True, slots=True)
class ServiceSnapshot:
    """One successful API response for one road and category."""

    road: str
    category: str
    received_count: int
    events: list[SnapshotEvent]


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    target_path = Path(db_path) if db_path is not None else DB_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(target_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db(db_path: Path | None = None) -> None:
    with closing(connect(db_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS markers (
                id INTEGER PRIMARY KEY,
                name TEXT,
                lat REAL NOT NULL CHECK (lat BETWEEN -90 AND 90),
                lon REAL NOT NULL CHECK (lon BETWEEN -180 AND 180),
                popup TEXT NOT NULL,
                tooltip TEXT NOT NULL,
                color TEXT NOT NULL
            )
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(markers)")}
        if "name" not in columns:
            db.execute("ALTER TABLE markers ADD COLUMN name TEXT")

        db.execute("""
            CREATE TABLE IF NOT EXISTS snapshots (
                id INTEGER PRIMARY KEY,
                collected_at TEXT NOT NULL,
                road TEXT NOT NULL,
                category TEXT NOT NULL,
                received_count INTEGER NOT NULL,
                event_count INTEGER NOT NULL
                    CHECK (event_count BETWEEN 0 AND received_count)
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY,
                snapshot_id INTEGER NOT NULL REFERENCES snapshots(id),
                external_id TEXT,
                title TEXT NOT NULL,
                subtitle TEXT NOT NULL,
                description TEXT NOT NULL,
                start_timestamp TEXT,
                lat REAL NOT NULL CHECK (lat BETWEEN -90 AND 90),
                lon REAL NOT NULL CHECK (lon BETWEEN -180 AND 180)
            )
        """)
        db.execute("""
            CREATE INDEX IF NOT EXISTS snapshots_road_category ON snapshots(road, category)
        """)
        db.execute("CREATE INDEX IF NOT EXISTS snapshots_category ON snapshots(category)")
        db.execute("CREATE INDEX IF NOT EXISTS events_snapshot ON events(snapshot_id)")
        db.execute("""
            CREATE VIEW IF NOT EXISTS event_history AS
            SELECT e.id, e.snapshot_id, s.collected_at, s.road, s.category, e.external_id,
                   e.title, e.subtitle, e.description, e.start_timestamp, e.lat, e.lon
            FROM events AS e JOIN snapshots AS s ON s.id = e.snapshot_id
        """)


def _replace_marker_rows(db: sqlite3.Connection, markers: Iterable[MapMarker]) -> None:
    db.execute("DELETE FROM markers")
    db.executemany(
        """INSERT INTO markers (name, lat, lon, popup, tooltip, color)
           VALUES (:name, :lat, :lon, :popup, :tooltip, :color)""",
        (marker.to_dict() for marker in markers),
    )


def replace_markers(markers: list[dict], db_path: Path | None = None) -> int:
    """Import marker dictionaries, including legacy markers from the seed file."""
    if not isinstance(markers, list):
        raise ValueError("Erwartet wird eine Liste von Markern.")

    valid_markers = []
    for position, marker in enumerate(markers, start=1):
        if not isinstance(marker, dict):
            print(f"Marker {position} übersprungen: kein Dictionary.")
            continue

        try:
            lat = float(marker["lat"])
            lon = float(marker["lon"])
        except (KeyError, TypeError, ValueError, OverflowError):
            print(f"Marker {position}: Koordinaten fehlen oder sind ungültig.")
            continue

        if not (
            math.isfinite(lat) and -90 <= lat <= 90
            and math.isfinite(lon) and -180 <= lon <= 180
        ):
            print(f"Marker {position}: Koordinaten außerhalb des gültigen Bereichs.")
            continue

        name = marker.get("name")
        valid_markers.append(MapMarker(
            name=str(name) if name is not None else None,
            lat=lat,
            lon=lon,
            popup=str(marker.get("popup", "No popup text provided")),
            tooltip=str(marker.get("tooltip", "No tooltip text provided")),
            color=str(marker.get("color", "red")),
        ))

    if markers and not valid_markers:
        raise ValueError("Keine gültigen Marker. Bestehende Daten bleiben erhalten.")

    with closing(connect(db_path)) as db, db:
        _replace_marker_rows(db, valid_markers)
    return len(valid_markers)


def _insert_snapshot(db: sqlite3.Connection, snapshot: ServiceSnapshot, collected_at: str) -> None:
    cursor = db.execute(
        """INSERT INTO snapshots (collected_at, road, category, received_count, event_count)
           VALUES (?, ?, ?, ?, ?)""",
        (collected_at, snapshot.road, snapshot.category,
         snapshot.received_count, len(snapshot.events)),
    )
    snapshot_id = cursor.lastrowid
    db.executemany(
        """INSERT INTO events
               (snapshot_id, external_id, title, subtitle, description, start_timestamp, lat, lon)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            (snapshot_id, event.external_id, event.marker.name, event.subtitle,
             event.description, event.start_timestamp, event.marker.lat, event.marker.lon)
            for event in snapshot.events
        ),
    )


def save_snapshots(snapshots: list[ServiceSnapshot], db_path: Path | None = None) -> int:
    """Commit one collection and its current marker set in a single transaction."""
    if not snapshots:
        return 0
    init_db(db_path)
    collected_at = datetime.now(timezone.utc).isoformat()
    markers = [event.marker for snapshot in snapshots for event in snapshot.events]

    with closing(connect(db_path)) as db, db:
        for snapshot in snapshots:
            _insert_snapshot(db, snapshot, collected_at)
        _replace_marker_rows(db, markers)
    return len(markers)


def get_events(
    road: str | None = None,
    category: str | None = None,
    *,
    db_path: Path | None = None,
) -> list[dict]:
    """Read event history, newest snapshots first. Both filters are optional."""
    query = "SELECT * FROM event_history"
    conditions = []
    values = []
    if road is not None:
        conditions.append("road = ?")
        values.append(road)
    if category is not None:
        conditions.append("category = ?")
        values.append(category)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY snapshot_id DESC, id"

    with closing(connect(db_path)) as db:
        return [dict(row) for row in db.execute(query, values)]


def get_markers(db_path: Path | None = None) -> list[dict]:
    with closing(connect(db_path)) as db:
        rows = db.execute("SELECT name, lat, lon, popup, tooltip, color FROM markers ORDER BY id")
        return [dict(row) for row in rows]


if __name__ == "__main__":
    with MARKERS_SEED_PATH.open("r", encoding="utf-8") as file:
        markers = json.load(file)

    init_db()
    count = replace_markers(markers)
    print(f"{count} Marker gespeichert.")
    print(f"Datenbank: {DB_PATH}")

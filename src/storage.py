"""SQLite persistence layer for map markers and Autobahn events."""

import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path

from src.config import DB_PATH, MARKERS_SEED_PATH


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection, ensuring the parent directory exists."""
    target_path = Path(db_path) if db_path is not None else DB_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(target_path, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def init_db(db_path: Path | None = None) -> None:
    """Create the markers table if needed and apply lightweight migrations."""
    with closing(connect(db_path)) as connection, connection:
        connection.execute("""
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

        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(markers)")
        }

        if "name" not in columns:
            connection.execute("ALTER TABLE markers ADD COLUMN name TEXT")


def replace_markers(markers: list[dict], db_path: Path | None = None) -> int:
    """Validate and replace all stored markers in a single transaction."""
    if not isinstance(markers, list):
        raise ValueError("Erwartet wird eine Liste von Markern.")

    rows = []

    for position, marker in enumerate(markers, start=1):
        if not isinstance(marker, dict):
            print(f"Marker {position} übersprungen: kein Dictionary.")
            continue

        try:
            lat = float(marker["lat"])
            lon = float(marker["lon"])
        except (KeyError, TypeError, ValueError):
            print(f"Marker {position}: Koordinaten fehlen oder sind ungültig.")
            continue

        if not (
            math.isfinite(lat)
            and -90 <= lat <= 90
            and math.isfinite(lon)
            and -180 <= lon <= 180
        ):
            print(f"Marker {position}: Koordinaten außerhalb des gültigen Bereichs.")
            continue

        name = marker.get("name")

        rows.append((
            str(name) if name is not None else None,
            lat,
            lon,
            str(marker.get("popup", "No popup text provided")),
            str(marker.get("tooltip", "No tooltip text provided")),
            str(marker.get("color", "red")),
        ))

    if markers and not rows:
        raise ValueError(
            "Keine gültigen Marker. Bestehende Daten bleiben erhalten."
        )

    with closing(connect(db_path)) as connection, connection:
        connection.execute("DELETE FROM markers")

        connection.executemany(
            """
            INSERT INTO markers (name, lat, lon, popup, tooltip, color)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

    return len(rows)


def get_markers(db_path: Path | None = None) -> list[dict]:
    """Return all stored markers ordered by insertion id."""
    with closing(connect(db_path)) as connection:
        rows = connection.execute(
            """
            SELECT name, lat, lon, popup, tooltip, color
            FROM markers
            ORDER BY id
            """
        ).fetchall()

    return [dict(row) for row in rows]


if __name__ == "__main__":
    with MARKERS_SEED_PATH.open("r", encoding="utf-8") as file:
        markers = json.load(file)

    init_db()
    count = replace_markers(markers)

    print(f"{count} Marker gespeichert.")
    print(f"Datenbank: {DB_PATH}")

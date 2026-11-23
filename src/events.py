import json
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from src.storage import connect


@dataclass(frozen=True)
class TrafficEvent:
    external_id: str
    road: str
    lat: float
    lon: float
    title: str = ""
    subtitle: str = ""
    description: tuple[str, ...] = ()
    start_timestamp: str = ""

    @classmethod
    def from_dict(cls, item: dict) -> "TrafficEvent":
        lines = item.get("description", [])

        if not isinstance(lines, list) or not all(
            isinstance(line, str) for line in lines
        ):
            raise ValueError("description muss eine Liste von Texten sein.")

        return cls(
            external_id=item["external_id"],
            road=item["road"],
            lat=float(item["lat"]),
            lon=float(item["lon"]),
            title=item.get("title", ""),
            subtitle=item.get("subtitle", ""),
            description=tuple(lines),
            start_timestamp=item.get("start_timestamp", ""),
        )


class EventStore:
    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path

        with closing(connect(db_path)) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS event_snapshots (
                    id INTEGER PRIMARY KEY,
                    category TEXT NOT NULL,
                    collected_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS snapshots_by_category
                ON event_snapshots(category, id);

                CREATE TABLE IF NOT EXISTS traffic_events (
                    snapshot_id INTEGER NOT NULL
                        REFERENCES event_snapshots(id),
                    road TEXT NOT NULL CHECK (length(trim(road)) > 0),
                    external_id TEXT NOT NULL
                        CHECK (length(trim(external_id)) > 0),
                    lat REAL NOT NULL CHECK (lat BETWEEN -90 AND 90),
                    lon REAL NOT NULL CHECK (lon BETWEEN -180 AND 180),
                    title TEXT NOT NULL,
                    subtitle TEXT NOT NULL,
                    description TEXT NOT NULL,
                    start_timestamp TEXT NOT NULL,
                    PRIMARY KEY (snapshot_id, road, external_id)
                );
            """)

    def save_snapshot(self, category: str, events: list[TrafficEvent]) -> int:
        category = category.strip()

        if not category:
            raise ValueError("Kategorie fehlt.")

        with closing(connect(self.db_path)) as db, db:
            db.execute("PRAGMA foreign_keys = ON")

            cursor = db.execute(
                """
                INSERT INTO event_snapshots (category, collected_at)
                VALUES (?, ?)
                """,
                (category, datetime.now(timezone.utc).isoformat()),
            )
            snapshot_id = cursor.lastrowid

            rows = []
            for event in events:
                row = asdict(event)
                row["snapshot_id"] = snapshot_id
                row["description"] = json.dumps(
                    event.description, ensure_ascii=False
                )
                rows.append(row)

            db.executemany("""
                INSERT INTO traffic_events (
                    snapshot_id, road, external_id, lat, lon,
                    title, subtitle, description, start_timestamp
                ) VALUES (
                    :snapshot_id, :road, :external_id, :lat, :lon,
                    :title, :subtitle, :description, :start_timestamp
                )
            """, rows)

        return snapshot_id

    def latest(self) -> list[dict]:
        with closing(connect(self.db_path)) as db:
            rows = db.execute("""
                SELECT e.external_id, e.road, e.lat, e.lon,
                       e.title, e.subtitle, e.description, e.start_timestamp,
                       s.category, s.collected_at
                FROM traffic_events AS e
                JOIN event_snapshots AS s ON s.id = e.snapshot_id
                WHERE s.id IN (
                    SELECT MAX(id)
                    FROM event_snapshots
                    GROUP BY category
                )
                ORDER BY s.category, e.road, e.external_id
            """).fetchall()

        result = []
        for row in rows:
            event = dict(row)
            event["description"] = json.loads(event["description"])
            result.append(event)

        return result

    def history(self) -> list[dict]:
        with closing(connect(self.db_path)) as db:
            rows = db.execute("""
                SELECT s.id, s.category, s.collected_at,
                       COUNT(e.external_id) AS event_count
                FROM event_snapshots AS s
                LEFT JOIN traffic_events AS e ON e.snapshot_id = s.id
                GROUP BY s.id
                ORDER BY s.id DESC
            """).fetchall()

        return [dict(row) for row in rows]
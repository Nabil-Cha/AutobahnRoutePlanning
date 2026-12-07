"""Tests for src.storage SQLite persistence and validation."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from src.models import MapMarker
from src.storage import (
    ServiceSnapshot, SnapshotEvent, connect, get_events, get_markers,
    init_db, replace_markers, save_snapshots,
)


class TestStorage(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test_autobahn.db"
        init_db(self.db_path)

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def test_replace_and_get_markers_filters_invalid_entries(self) -> None:
        markers = [
            {
                "name": "Frankfurt",
                "lat": 50.1109,
                "lon": 8.6821,
                "popup": "Frankfurt am Main",
                "tooltip": "Frankfurt",
                "color": "red",
            },
            {"lat": 95.0, "lon": 8.0},  # out of range lat
            {"tooltip": "missing coordinates"},
            "not-a-dict",
        ]

        stored_count = replace_markers(markers, db_path=self.db_path)
        self.assertEqual(stored_count, 1)

        loaded = get_markers(db_path=self.db_path)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["name"], "Frankfurt")
        self.assertAlmostEqual(loaded[0]["lat"], 50.1109)
        self.assertAlmostEqual(loaded[0]["lon"], 8.6821)

    def test_replace_markers_rejects_all_invalid_non_empty_list(self) -> None:
        replace_markers(
            [{"lat": 50.0, "lon": 8.0}],
            db_path=self.db_path,
        )

        with self.assertRaises(ValueError):
            replace_markers([{"tooltip": "no coords"}], db_path=self.db_path)

        # Existing valid data should remain untouched
        self.assertEqual(len(get_markers(db_path=self.db_path)), 1)


    def make_snapshot(self, road: str, category: str, title: str) -> ServiceSnapshot:
        marker = MapMarker(lat=50.05, lon=8.65, popup=title, tooltip=title, name=title)
        event = SnapshotEvent(
            marker=marker, external_id="id-1", subtitle="", description="", start_timestamp=None
        )
        return ServiceSnapshot(road=road, category=category, received_count=1, events=[event])

    def test_filters_and_history_across_collections(self) -> None:
        save_snapshots([
            self.make_snapshot("A5", "warning", "Stau"),
            self.make_snapshot("A5", "roadworks", "Baustelle"),
            self.make_snapshot("A3", "warning", "Nebel"),
        ], self.db_path)
        save_snapshots([self.make_snapshot("A5", "warning", "Stauende")], self.db_path)

        def titles(**filters: str) -> list[str]:
            return [row["title"] for row in get_events(db_path=self.db_path, **filters)]

        self.assertEqual(titles(road="A5", category="warning"), ["Stauende", "Stau"])
        self.assertCountEqual(titles(road="A5"), ["Baustelle", "Stau", "Stauende"])
        self.assertCountEqual(titles(category="warning"), ["Nebel", "Stau", "Stauende"])
        self.assertEqual(titles(road="A5", category="closure"), [])
        self.assertEqual(len(titles()), 4)
        self.assertEqual([m["name"] for m in get_markers(self.db_path)], ["Stauende"])

        save_snapshots([ServiceSnapshot("A5", "warning", 0, [])], self.db_path)
        self.assertEqual(get_markers(self.db_path), [])
        self.assertEqual(len(titles()), 4)
        with closing(connect(self.db_path)) as db:
            last = db.execute("SELECT * FROM snapshots ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(last["event_count"], 0)
        self.assertTrue(last["collected_at"])

    def test_failed_write_rolls_back_whole_collection(self) -> None:
        previous = self.make_snapshot("A5", "warning", "Vorher")
        save_snapshots([previous], self.db_path)
        invalid = self.make_snapshot("A3", "closure", "Ungültig")
        invalid.events[0].marker.lat = 120.0

        with self.assertRaises(sqlite3.IntegrityError):
            save_snapshots([self.make_snapshot("A5", "warning", "Neu"), invalid], self.db_path)

        self.assertEqual([m["name"] for m in get_markers(self.db_path)], ["Vorher"])
        self.assertEqual([e["title"] for e in get_events(db_path=self.db_path)], ["Vorher"])
        with closing(connect(self.db_path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0], 1)

    def test_init_db_preserves_an_older_marker_table(self) -> None:
        legacy_path = self.db_path.with_name("legacy.db")
        with closing(sqlite3.connect(legacy_path)) as db, db:
            db.execute("""CREATE TABLE markers (
                id INTEGER PRIMARY KEY, lat, lon, popup, tooltip, color
            )""")
            db.execute("INSERT INTO markers VALUES (1, 50.0, 8.0, 'Alt', 'A5', 'red')")

        init_db(legacy_path)
        init_db(legacy_path)
        marker, = get_markers(legacy_path)
        self.assertIsNone(marker["name"])
        self.assertEqual(marker["popup"], "Alt")
        self.assertEqual(get_events(db_path=legacy_path), [])


if __name__ == "__main__":
    unittest.main()

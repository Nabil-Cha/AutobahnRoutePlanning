"""Model and integration tests using representative Autobahn API JSON."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from src.collector import event_to_marker
from src.map_view import create_map
from src.models import parse_event
from src.storage import ServiceSnapshot, SnapshotEvent, get_events, get_markers, save_snapshots


SAMPLE = """
{
    "identifier": "A5-123",
    "title": " <b>Frankfurter</b>   Kreuz &amp; Umgebung ",
    "subtitle": " Frankfurt   -> Darmstadt ",
    "description": ["<p>Fahrbahn<br>gesperrt.</p>", "  Umleitung   U1  ", null],
    "coordinate": {"lat": "50.05", "long": "8.65"},
    "startTimestamp": "2026-12-01T10:00:00Z",
    "endTimestamp": "2026-12-02T18:00:00+01:00"
}
"""


class TestModels(unittest.TestCase):
    def setUp(self):
        self.raw = json.loads(SAMPLE)

    def test_normalizes_api_fields_and_keeps_plain_text(self):
        event = parse_event(self.raw, " a 5 ", " ROADWORKS ")
        self.assertEqual(event.to_dict(), {
            "event_id": "A5-123", "road": "A5", "category": "roadworks",
            "title": "Frankfurter Kreuz & Umgebung", "subtitle": "Frankfurt -> Darmstadt",
            "description": "Fahrbahn gesperrt.\nUmleitung U1", "lat": 50.05, "lon": 8.65,
            "start_time": self.raw["startTimestamp"], "end_time": self.raw["endTimestamp"],
            "color": "orange", "icon": "wrench",
        })

    def test_skips_bad_items_or_coordinates(self):
        for coord in [None, [], {}, {"lat": 50}, {"lat": True, "long": 8},
                      {"lat": [], "long": 8}, {"lat": "NaN", "long": 8},
                      {"lat": 91, "long": 8}, {"lat": 50, "long": -181}]:
            with self.subTest(coord=coord):
                self.assertIsNone(parse_event({"coordinate": coord}, "A5", "warning"))
        self.assertIsNone(parse_event(None, "A5", "warning"))
        self.assertIsNone(parse_event(self.raw, "", "warning"))
        self.assertIsNone(parse_event(self.raw, "A5", "unknown"))

    def test_valid_coordinates_with_missing_or_malformed_optional_fields(self):
        event = parse_event({
            "coordinate": {"lat": 0, "long": -180},
            "title": {}, "description": [False, {}, None], "endTimestamp": "irgendwann",
        }, "A3", "closure")
        self.assertEqual((event.lat, event.lon), (0.0, -180.0))
        self.assertEqual((event.title, event.description, event.subtitle), ("A3", "", ""))
        self.assertIsNone(event.event_id)
        self.assertIsNone(event.start_time)
        self.assertIsNone(event.end_time)

    def test_plain_text_and_markup_in_popups(self):
        raw = dict(self.raw, title="Kreuz <Süd>", description="<style>.red{}</style> Öl &amp; Sand")
        event = parse_event(raw, "A5", "warning")
        self.assertEqual(event.title, "Kreuz <Süd>")
        self.assertEqual(event.description, "Öl & Sand")
        self.assertIn("Kreuz &lt;Süd&gt;", event.to_marker_dict()["tooltip"])
        self.assertIn("Öl &amp; Sand", event.to_marker_dict()["popup"])

    def test_all_categories_reach_the_route_map_with_their_icons(self):
        for category, color, icon in [
            ("warning", "red", "warning-sign"),
            ("roadworks", "orange", "wrench"),
            ("closure", "darkred", "ban-circle"),
        ]:
            with self.subTest(category=category):
                marker = event_to_marker(self.raw, "A5", category)
                self.assertEqual((marker["color"], marker["icon"]), (color, icon))
                self.assertIn(icon, create_map([marker]))

    def test_updates_ticket18_database_and_keeps_old_history(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "autobahn.db"
            with closing(sqlite3.connect(path)) as db, db:
                db.executescript("""
                    CREATE TABLE markers (id INTEGER PRIMARY KEY, name, lat, lon, popup, tooltip, color);
                    CREATE TABLE snapshots (id INTEGER PRIMARY KEY, collected_at, road, category,
                                            received_count, event_count);
                    CREATE TABLE events (id INTEGER PRIMARY KEY, snapshot_id, external_id, title,
                                         subtitle, description, start_timestamp, lat, lon);
                    CREATE VIEW event_history AS SELECT title FROM events;
                    INSERT INTO snapshots VALUES (1, '2026-12-01', 'A3', 'warning', 1, 1);
                    INSERT INTO events VALUES (1, 1, 'alt', 'Alter Stau', '', '', NULL, 50, 8);
                """)
            event = parse_event(self.raw, "A5", "closure")
            batch = ServiceSnapshot(event.road, event.category, 1, [SnapshotEvent.from_event(event)])
            save_snapshots([batch], path)
            old, = get_events("A3", "warning", db_path=path)
            current, = get_events("A5", "closure", db_path=path)
            self.assertEqual(old["title"], "Alter Stau")
            self.assertIsNone(old["end_timestamp"])
            self.assertEqual(current["end_timestamp"], event.end_time)
            self.assertEqual(get_markers(path), [event.to_marker_dict()])


if __name__ == "__main__":
    unittest.main()

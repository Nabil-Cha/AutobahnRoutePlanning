"""Collector tests use a mocked API and a real, temporary SQLite database."""

import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from src.api_client import AutobahnApiError
from src.collector import CollectionSummary, collect_once, event_to_marker, main
from src.storage import connect, get_events, get_markers


class TestCollector(unittest.TestCase):
    def setUp(self) -> None:
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.db_path = Path(directory) / "data" / "autobahn.db"
        client_class = self.enterContext(patch("src.collector.AutobahnClient", autospec=True))
        self.client = client_class.return_value
        self.client.list_roads.return_value = ["A5"]
        self.roadwork = {
            "identifier": "work-1",
            "coordinate": {"lat": "50.05", "long": "8.65"},
            "title": " A5 | Kreuz <Süd> ",
            "subtitle": "Frankfurt -> Darmstadt",
            "description": [" Baustelle ", "", "Rechte Spur gesperrt"],
            "startTimestamp": "2026-12-01T10:00:00Z",
        }

    def test_collect_once_cleans_events_and_records_empty_responses(self) -> None:
        self.client.list_service.side_effect = lambda road, category: (
            [self.roadwork, {"title": "Ohne Koordinaten"}] if category == "roadworks" else []
        )

        result = collect_once(self.db_path)

        self.assertEqual(result, CollectionSummary(stored_count=1, failed_requests=0))
        self.assertEqual(self.client.list_service.call_count, 3)
        event, = get_events("A5", "roadworks", db_path=self.db_path)
        self.assertEqual(event["external_id"], "work-1")
        self.assertEqual(event["title"], "A5 | Kreuz <Süd>")
        self.assertEqual(event["description"], "Baustelle\nRechte Spur gesperrt")
        self.assertEqual(event["start_timestamp"], self.roadwork["startTimestamp"])
        marker, = get_markers(self.db_path)
        self.assertEqual((marker["lat"], marker["lon"]), (50.05, 8.65))
        self.assertEqual(marker["color"], "orange")
        self.assertIn("Kreuz &lt;Süd&gt;", marker["popup"])

        with closing(connect(self.db_path)) as db:
            rows = db.execute("SELECT category, received_count, event_count FROM snapshots")
            counts = {row["category"]: (row["received_count"], row["event_count"]) for row in rows}
        self.assertEqual(counts, {"roadworks": (2, 1), "warning": (0, 0), "closure": (0, 0)})

    def test_partial_failure_saves_only_successful_responses(self) -> None:
        def reply(road: str, category: str) -> list[dict]:
            if category == "warning":
                raise AutobahnApiError("offline")
            return [self.roadwork] if category == "roadworks" else []

        self.client.list_service.side_effect = reply
        with self.assertLogs("src.collector", level="WARNING"):
            result = collect_once(self.db_path)

        self.assertEqual(result, CollectionSummary(stored_count=1, failed_requests=1))
        with closing(connect(self.db_path)) as db:
            categories = {row["category"] for row in db.execute("SELECT category FROM snapshots")}
        self.assertEqual(categories, {"closure", "roadworks"})

    def test_total_failure_preserves_previous_collection(self) -> None:
        self.client.list_service.side_effect = lambda road, category: (
            [self.roadwork] if category == "roadworks" else []
        )
        collect_once(self.db_path)
        before = get_events(db_path=self.db_path)
        self.client.list_service.side_effect = AutobahnApiError("offline")
        with self.assertLogs("src.collector", level="WARNING"), self.assertRaises(AutobahnApiError):
            collect_once(self.db_path)
        self.assertEqual(get_events(db_path=self.db_path), before)
        self.assertEqual(len(get_markers(self.db_path)), 1)
        with closing(connect(self.db_path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0], 3)

    def test_event_to_marker_includes_road_id_and_service(self) -> None:
        marker = event_to_marker(self.roadwork, " a 5 ", "roadworks")
        self.assertIsNotNone(marker)
        self.assertEqual(marker["road_id"], "A5")
        self.assertEqual(marker["service"], "roadworks")


class TestCollectorCLI(unittest.TestCase):
    @patch("src.collector.time.sleep")
    @patch("src.collector.collect_once", return_value=CollectionSummary(1, 0))
    def test_once_returns_after_first_collection(self, collect, sleep) -> None:
        with self.assertLogs("src.collector", level="INFO"):
            self.assertEqual(main(["--once"]), 0)
        collect.assert_called_once_with()
        sleep.assert_not_called()

    @patch("src.collector.COLLECTION_INTERVAL_SECONDS", 17)
    @patch("src.collector.time.sleep", side_effect=[None, KeyboardInterrupt()])
    @patch("src.collector.collect_once", side_effect=[
        AutobahnApiError("offline"), CollectionSummary(1, 0),
    ])
    def test_periodic_runner_waits_and_retries(self, collect, sleep) -> None:
        with self.assertLogs("src.collector", level="INFO"):
            self.assertEqual(main([]), 0)
        self.assertEqual(collect.call_count, 2)
        self.assertEqual([call.args for call in sleep.call_args_list], [(17,), (17,)])


if __name__ == "__main__":
    unittest.main()

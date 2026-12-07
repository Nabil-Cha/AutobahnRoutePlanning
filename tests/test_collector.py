"""Tests for API event collection and marker conversion."""

import unittest
from unittest.mock import Mock, patch

from src.api_client import AutobahnApiError
from src.collector import collect_once


class TestCollector(unittest.TestCase):
    @patch("src.collector.replace_markers", return_value=1)
    @patch("src.collector.AutobahnClient")
    def test_collect_once_converts_and_persists_api_events(
        self,
        client_class: Mock,
        replace: Mock,
    ) -> None:
        client = client_class.return_value
        client.list_roads.return_value = ["A1"]
        client.list_service.side_effect = [
            [
                {
                    "coordinate": {"lat": "52.5", "long": "13.4"},
                    "title": "A1 | Baustelle",
                    "subtitle": "Berlin Richtung Hamburg",
                    "description": ["Fahrbahn gesperrt"],
                }
            ],
            [],
            [],
        ]

        count = collect_once()

        self.assertEqual(count.stored_count, 1)
        self.assertEqual(count.failed_requests, 0)
        marker = replace.call_args.args[0][0]
        self.assertEqual((marker["lat"], marker["lon"]), (52.5, 13.4))
        self.assertEqual(marker["color"], "orange")
        self.assertEqual(marker["road_id"], "A1")
        self.assertEqual(marker["service"], "roadworks")
        self.assertIn("Fahrbahn gesperrt", marker["popup"])
        self.assertEqual(client.list_service.call_count, 3)

    @patch("src.collector.replace_markers", return_value=0)
    @patch("src.collector.AutobahnClient")
    def test_collect_once_skips_events_without_coordinates(
        self,
        client_class: Mock,
        replace: Mock,
    ) -> None:
        client = client_class.return_value
        client.list_roads.return_value = ["A1"]
        client.list_service.side_effect = [
            [{"title": "Ohne Koordinaten"}],
            [],
            [],
        ]

        self.assertEqual(collect_once().stored_count, 0)
        replace.assert_called_once_with([])

    @patch("src.collector.replace_markers", return_value=0)
    @patch("src.collector.AutobahnClient")
    def test_collect_once_keeps_running_when_one_service_fails(
        self,
        client_class: Mock,
        replace: Mock,
    ) -> None:
        client = client_class.return_value
        client.list_roads.return_value = ["A1"]

        def list_service(road_id: str, service: str) -> list[dict[str, object]]:
            if service == "warning":
                raise AutobahnApiError("temporärer API-Fehler")
            return []

        client.list_service.side_effect = list_service

        with self.assertLogs("src.collector", level="WARNING"):
            result = collect_once()

        self.assertEqual(result.failed_requests, 1)
        replace.assert_called_once_with([])


if __name__ == "__main__":
    unittest.main()

"""Tests for the Autobahn API client."""

import unittest
from unittest.mock import Mock, patch

import requests

from src.api_client import AutobahnApiError, AutobahnClient


class TestAutobahnClient(unittest.TestCase):
    @patch("src.api_client.requests.get")
    def test_list_roads_returns_roads_from_api(self, get: Mock) -> None:
        get.return_value.json.return_value = {"roads": ["A1", "A3"]}

        roads = AutobahnClient().list_roads()

        self.assertEqual(roads, ["A1", "A3"])
        get.assert_called_once_with(
            "https://verkehr.autobahn.de/o/autobahn/",
            timeout=10.0,
        )

    @patch("src.api_client.requests.get")
    def test_list_service_handles_no_content(self, get: Mock) -> None:
        get.return_value.status_code = 204

        events = AutobahnClient().list_service("A1", "warning")

        self.assertEqual(events, [])

    @patch("src.api_client.requests.get")
    def test_list_service_raises_for_http_errors(self, get: Mock) -> None:
        get.return_value.raise_for_status.side_effect = requests.HTTPError("not found")

        with self.assertRaises(AutobahnApiError):
            AutobahnClient().list_service("A1", "warning")

    @patch("src.api_client.requests.get")
    def test_list_roads_rejects_invalid_payload(self, get: Mock) -> None:
        get.return_value.json.return_value = {"roads": "A1"}

        with self.assertRaises(AutobahnApiError):
            AutobahnClient().list_roads()

    @patch("src.api_client.requests.get")
    def test_list_service_rejects_payload_without_service_key(self, get: Mock) -> None:
        get.return_value.json.return_value = {}

        with self.assertRaises(AutobahnApiError):
            AutobahnClient().list_service("A1", "warning")


if __name__ == "__main__":
    unittest.main()

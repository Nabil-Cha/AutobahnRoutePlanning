"""Tests for route-only traffic marker display in the Flask application."""

import unittest
from unittest.mock import Mock, patch

from src.app import create_app
from src.route_search import RouteSearchError, RouteSearchResult


class TestApp(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    @patch("src.app.create_map", return_value="<map></map>")
    def test_homepage_starts_with_an_empty_map(self, create_map: Mock) -> None:
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Gib Start und Ziel ein", response.data)
        create_map.assert_called_once_with([])

    @patch("src.app.create_map", return_value="<map></map>")
    @patch("src.app.search_route")
    def test_search_displays_only_markers_from_the_requested_route(
        self,
        search_route: Mock,
        create_map: Mock,
    ) -> None:
        markers = [{
            "name": "Baustelle",
            "lat": 50.0,
            "lon": 8.0,
            "popup": "Baustelle auf der A5",
            "tooltip": "Baustelle",
            "color": "orange",
        }]
        search_route.return_value = RouteSearchResult(
            "Frankfurt",
            "Darmstadt",
            [(50.0, 8.0), (49.9, 8.7)],
            ["A5"],
            markers,
            0,
        )

        response = self.client.post(
            "/search",
            data={"origin": "Frankfurt", "destination": "Darmstadt"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Baustelle auf der A5", response.data)
        self.assertEqual(create_map.call_args.args[0], markers)

    @patch("src.app.create_map", return_value="<map></map>")
    @patch("src.app.search_route", side_effect=RouteSearchError("Route nicht gefunden"))
    def test_failed_search_does_not_show_any_traffic_markers(
        self,
        search_route: Mock,
        create_map: Mock,
    ) -> None:
        response = self.client.post(
            "/search",
            data={"origin": "Unbekannt", "destination": "Darmstadt"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Route nicht gefunden", response.data)
        self.assertEqual(create_map.call_args.args[0], [])


if __name__ == "__main__":
    unittest.main()

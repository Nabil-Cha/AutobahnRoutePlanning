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
    def test_search_filters_results_by_motorway_and_service(
        self,
        search_route: Mock,
        create_map: Mock,
    ) -> None:
        markers = [
            {
                "name": "Baustelle",
                "lat": 50.0,
                "lon": 8.0,
                "popup": "Baustelle auf der A5",
                "tooltip": "Baustelle",
                "color": "orange",
                "road_id": "A5",
                "service": "roadworks",
            },
            {
                "name": "Sperrung",
                "lat": 50.1,
                "lon": 8.1,
                "popup": "Sperrung auf der A5",
                "tooltip": "Sperrung",
                "color": "darkred",
                "road_id": "A5",
                "service": "closure",
            },
            {
                "name": "Warnung",
                "lat": 50.2,
                "lon": 8.2,
                "popup": "Warnung auf der A3",
                "tooltip": "Warnung",
                "color": "red",
                "road_id": "A3",
                "service": "warning",
            },
        ]
        search_route.return_value = RouteSearchResult(
            "Frankfurt",
            "Darmstadt",
            [(50.0, 8.0), (49.9, 8.7)],
            ["A3", "A5"],
            markers,
            0,
        )

        response = self.client.post(
            "/search",
            data={
                "origin": "Frankfurt",
                "destination": "Darmstadt",
                "motorways": "a 5",
                "services": ["roadworks"],
                "filters_enabled": "true",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Baustelle auf der A5", response.data)
        self.assertNotIn(b"Sperrung auf der A5", response.data)
        self.assertNotIn(b"Warnung auf der A3", response.data)
        self.assertIn(b'value="a 5"', response.data)
        response_text = response.get_data(as_text=True)
        self.assertRegex(
            response_text,
            r'name="services" value="roadworks"\s+checked',
        )
        self.assertNotRegex(
            response_text,
            r'name="services" value="closure"\s+checked',
        )
        self.assertEqual(create_map.call_args.args[0], [markers[0]])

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

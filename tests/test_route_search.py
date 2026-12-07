"""Tests for route geocoding, route parsing, and event filtering."""

import unittest
from unittest.mock import Mock, patch

from src.api_client import AutobahnApiError
from src.route_search import (
    RouteSearchError,
    _distance_to_route_meters,
    _route_between,
    search_route,
)


class TestRouteSearch(unittest.TestCase):
    @patch("src.route_search.requests.get")
    def test_route_parsing_extracts_motorways_and_lat_lon_geometry(
        self,
        get: Mock,
    ) -> None:
        get.return_value.json.return_value = {
            "code": "Ok",
            "routes": [{
                "geometry": {"coordinates": [[8.0, 50.0], [8.1, 50.1]]},
                "legs": [{
                    "steps": [{"name": "A 5", "ref": "A5"}],
                }],
            }],
        }

        route, roads = _route_between((50.0, 8.0), (50.1, 8.1))

        self.assertEqual(route, [(50.0, 8.0), (50.1, 8.1)])
        self.assertEqual(roads, ["A5"])

    def test_route_distance_matches_route_and_rejects_nearby_roads(self) -> None:
        route = [(50.0, 8.0), (50.0, 8.1)]

        self.assertEqual(_distance_to_route_meters((50.0, 8.05), route), 0)
        self.assertLess(_distance_to_route_meters((50.0002, 8.05), route), 50)
        self.assertGreater(_distance_to_route_meters((50.001, 8.05), route), 50)

    @patch("src.route_search._geocode", side_effect=[(50.0, 8.0), (50.1, 8.1)])
    @patch("src.route_search._route_between")
    @patch("src.route_search.AutobahnClient")
    def test_search_route_returns_only_events_on_route(
        self,
        client_class: Mock,
        route_between: Mock,
        geocode: Mock,
    ) -> None:
        route_between.return_value = ([(50.0, 8.0), (50.0, 8.1)], ["A5"])
        client = client_class.return_value
        client.list_service.side_effect = lambda road, service: (
            [
                {
                    "coordinate": {"lat": "50.0002", "long": "8.05"},
                    "title": "Baustelle auf der Route",
                },
                {
                    "coordinate": {"lat": "50.005", "long": "8.05"},
                    "title": "Baustelle neben der Route",
                },
                {
                    "coordinate": {"lat": "50.1", "long": "8.05"},
                    "title": "Baustelle weit entfernt",
                },
            ]
            if service == "roadworks"
            else []
        )

        result = search_route("Frankfurt", "Darmstadt")

        self.assertEqual(result.roads, ["A5"])
        self.assertEqual(len(result.markers), 1)
        self.assertIn("Baustelle auf der Route", result.markers[0]["popup"])
        self.assertEqual(result.markers[0]["road_id"], "A5")
        self.assertEqual(result.markers[0]["service"], "roadworks")
        self.assertEqual(client.list_service.call_count, 3)

    @patch("src.route_search._geocode", side_effect=[(50.0, 8.0), (50.1, 8.1)])
    @patch(
        "src.route_search._route_between",
        return_value=([(50.0, 8.0), (50.1, 8.1)], ["A5"]),
    )
    @patch("src.route_search.AutobahnClient")
    def test_search_route_raises_when_all_event_requests_fail(
        self,
        client_class: Mock,
        route_between: Mock,
        geocode: Mock,
    ) -> None:
        client_class.return_value.list_service.side_effect = AutobahnApiError("offline")

        with self.assertRaises(RouteSearchError):
            search_route("Frankfurt", "Darmstadt")


if __name__ == "__main__":
    unittest.main()

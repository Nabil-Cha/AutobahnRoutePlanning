"""Tests for route geocoding, route parsing, alternatives, ranking, and event filtering."""

import unittest
from unittest.mock import Mock, patch

from src.api_client import AutobahnApiError
from src.route_search import (
    EventCounts,
    RouteSearchError,
    _ParsedRoute,
    _distance_to_route_meters,
    _route_between,
    _routes_between,
    format_distance,
    format_duration,
    search_route,
)


class TestRouteSearch(unittest.TestCase):
    def test_format_helpers(self) -> None:
        self.assertEqual(format_distance(12340), "12,3 km")
        self.assertEqual(format_duration(0), "0 Min.")
        self.assertEqual(format_duration(20), "1 Min.")
        self.assertEqual(format_duration(1500), "25 Min.")
        self.assertEqual(format_duration(3600), "1 Std.")
        self.assertEqual(format_duration(5400), "1 Std. 30 Min.")

    @patch("src.route_search.requests.get")
    def test_route_parsing_extracts_motorways_and_lat_lon_geometry(
        self,
        get: Mock,
    ) -> None:
        get.return_value.json.return_value = {
            "code": "Ok",
            "routes": [{
                "distance": 32500.0,
                "duration": 1800.0,
                "geometry": {"coordinates": [[8.0, 50.0], [8.1, 50.1]]},
                "legs": [{
                    "steps": [{"name": "A 5", "ref": "A5"}],
                }],
            }],
        }

        route, roads = _route_between((50.0, 8.0), (50.1, 8.1))

        self.assertEqual(route, [(50.0, 8.0), (50.1, 8.1)])
        self.assertEqual(roads, ["A5"])
        self.assertEqual(get.call_args.kwargs["params"]["alternatives"], "true")

    @patch("src.route_search.requests.get")
    def test_routes_between_caps_at_three_alternatives_and_parses_metrics(
        self,
        get: Mock,
    ) -> None:
        raw_routes = [
            {
                "distance": 10000 * (idx + 1),
                "duration": 600 * (idx + 1),
                "geometry": {"coordinates": [[8.0, 50.0], [8.1 + idx * 0.1, 50.1]]},
                "legs": [{"steps": [{"name": f"A {idx + 1}", "ref": f"A{idx + 1}"}]}],
            }
            for idx in range(4)
        ]
        get.return_value.json.return_value = {"code": "Ok", "routes": raw_routes}

        parsed = _routes_between((50.0, 8.0), (50.1, 8.1))

        self.assertEqual(len(parsed), 3)
        self.assertEqual(parsed[0].distance_meters, 10000.0)
        self.assertEqual(parsed[1].duration_seconds, 1200.0)
        self.assertEqual(parsed[2].roads, ["A3"])

    @patch("src.route_search.requests.get")
    def test_routes_between_rejects_boolean_or_negative_metrics(
        self,
        get: Mock,
    ) -> None:
        get.return_value.json.return_value = {
            "code": "Ok",
            "routes": [{
                "distance": True,
                "duration": 600,
                "geometry": {"coordinates": [[8.0, 50.0], [8.1, 50.1]]},
                "legs": [],
            }],
        }

        with self.assertRaises(RouteSearchError):
            _routes_between((50.0, 8.0), (50.1, 8.1))

    def test_route_distance_matches_route_and_rejects_nearby_roads(self) -> None:
        route = [(50.0, 8.0), (50.0, 8.1)]

        self.assertEqual(_distance_to_route_meters((50.0, 8.05), route), 0)
        self.assertLess(_distance_to_route_meters((50.0002, 8.05), route), 50)
        self.assertGreater(_distance_to_route_meters((50.001, 8.05), route), 50)

    @patch("src.route_search._geocode", side_effect=[(50.0, 8.0), (50.1, 8.1)])
    @patch("src.route_search._routes_between")
    @patch("src.route_search.AutobahnClient")
    def test_search_route_returns_only_events_on_route(
        self,
        client_class: Mock,
        routes_between: Mock,
        geocode: Mock,
    ) -> None:
        routes_between.return_value = [
            _ParsedRoute([(50.0, 8.0), (50.0, 8.1)], ["A5"], 25000.0, 1500.0),
        ]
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
        self.assertEqual(len(result.routes), 1)
        self.assertEqual(result.routes[0].counts, EventCounts(0, 0, 1))
        self.assertTrue(result.routes[0].is_recommended)

    @patch("src.route_search._geocode", side_effect=[(50.0, 8.0), (50.1, 8.1)])
    @patch("src.route_search._routes_between")
    @patch("src.route_search.AutobahnClient")
    def test_search_route_deduplicates_api_calls_and_recommends_route_without_closures(
        self,
        client_class: Mock,
        routes_between: Mock,
        geocode: Mock,
    ) -> None:
        routes_between.return_value = [
            _ParsedRoute([(50.0, 8.0), (50.0, 8.1)], ["A5"], 30000.0, 1500.0),
            _ParsedRoute([(50.0, 8.0), (50.1, 8.1)], ["A5", "A67"], 34000.0, 1800.0),
        ]
        client = client_class.return_value

        def list_service(road: str, service: str) -> list[dict[str, object]]:
            if road == "A5" and service == "closure":
                return [{
                    "coordinate": {"lat": "50.0", "long": "8.05"},
                    "title": "Vollsperrung A5",
                }]
            if road == "A67" and service == "roadworks":
                return [{
                    "coordinate": {"lat": "50.05", "long": "8.05"},
                    "title": "Baustelle A67",
                }]
            return []

        client.list_service.side_effect = list_service

        result = search_route("Frankfurt", "Darmstadt")

        # Shared A5 + A67 = 2 unique roads * 3 services = 6 calls (not 9)
        self.assertEqual(client.list_service.call_count, 6)
        self.assertEqual(result.recommended_index, 1)
        self.assertFalse(result.routes[0].is_recommended)
        self.assertTrue(result.routes[1].is_recommended)
        self.assertEqual(result.routes[0].counts, EventCounts(closures=1, warnings=0, roadworks=0))
        self.assertEqual(result.routes[1].counts, EventCounts(closures=0, warnings=0, roadworks=1))
        self.assertEqual(result.roads, ["A5", "A67"])

    @patch("src.route_search._geocode", side_effect=[(50.0, 8.0), (50.1, 8.1)])
    @patch("src.route_search._routes_between")
    @patch("src.route_search.AutobahnClient")
    def test_search_route_ranking_prefers_fewer_warnings_then_roadworks_then_faster(
        self,
        client_class: Mock,
        routes_between: Mock,
        geocode: Mock,
    ) -> None:
        routes_between.return_value = [
            _ParsedRoute([(50.0, 8.0), (50.0, 8.1)], ["A1"], 20000.0, 1000.0),
            _ParsedRoute([(50.0, 8.0), (50.1, 8.0)], ["A2"], 25000.0, 1400.0),
            _ParsedRoute([(50.0, 8.0), (50.1, 8.1)], ["A3"], 24000.0, 1200.0),
        ]
        client = client_class.return_value

        def list_service(road: str, service: str) -> list[dict[str, object]]:
            if road == "A1" and service == "warning":
                return [{"coordinate": {"lat": "50.0", "long": "8.05"}, "title": "Stau A1"}]
            if road == "A2" and service == "roadworks":
                return [{"coordinate": {"lat": "50.05", "long": "8.0"}, "title": "Baustelle A2"}]
            if road == "A3" and service == "roadworks":
                return [{"coordinate": {"lat": "50.05", "long": "8.05"}, "title": "Baustelle A3"}]
            return []

        client.list_service.side_effect = list_service

        result = search_route("Frankfurt", "Darmstadt")

        # Route 0 has 1 warning; Routes 1 & 2 have 0 warnings and 1 roadwork; Route 2 is faster
        self.assertEqual(result.recommended_index, 2)

    @patch("src.route_search._geocode", side_effect=[(50.0, 8.0), (50.1, 8.1)])
    @patch(
        "src.route_search._routes_between",
        return_value=[
            _ParsedRoute([(50.0, 8.0), (50.1, 8.1)], ["A5"], 10000.0, 600.0),
        ],
    )
    @patch("src.route_search.AutobahnClient")
    def test_search_route_raises_when_all_event_requests_fail(
        self,
        client_class: Mock,
        routes_between: Mock,
        geocode: Mock,
    ) -> None:
        client_class.return_value.list_service.side_effect = AutobahnApiError("offline")

        with self.assertRaises(RouteSearchError):
            search_route("Frankfurt", "Darmstadt")


if __name__ == "__main__":
    unittest.main()

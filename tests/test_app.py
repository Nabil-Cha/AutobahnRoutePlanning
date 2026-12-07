"""Tests for route-only traffic marker display, summaries, and route switching."""

import unittest
from unittest.mock import Mock, patch

from src.app import create_app
from src.route_search import EventCounts, RouteOption, RouteSearchError, RouteSearchResult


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
    @patch("src.app.search_route")
    def test_single_route_search_shows_summary_without_comparison(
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
        option = RouteOption(
            index=0,
            route=[(50.0, 8.0), (49.9, 8.7)],
            roads=["A5"],
            distance_meters=31200.0,
            duration_seconds=1680.0,
            markers=markers,
            counts=EventCounts(closures=0, warnings=0, roadworks=1),
            is_recommended=True,
        )
        search_route.return_value = RouteSearchResult(
            "Frankfurt",
            "Darmstadt",
            option.route,
            option.roads,
            markers,
            0,
            routes=[option],
            recommended_index=0,
        )

        response = self.client.post(
            "/search",
            data={"origin": "Frankfurt", "destination": "Darmstadt"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"31,2 km", response.data)
        self.assertIn(b"28 Min.", response.data)
        self.assertIn(b"1 Baustelle", response.data)
        self.assertNotIn(b"Routenvergleich", response.data)

    @patch("src.app.create_map", return_value="<map></map>")
    @patch("src.app.search_route")
    def test_multi_route_comparison_switch_uses_cache_and_shows_closure_warning(
        self,
        search_route: Mock,
        create_map: Mock,
    ) -> None:
        closure_marker = {
            "name": "Sperrung",
            "lat": 50.0,
            "lon": 8.0,
            "popup": "Vollsperrung A5",
            "tooltip": "Sperrung: Vollsperrung A5",
            "color": "darkred",
        }
        roadwork_marker = {
            "name": "Baustelle",
            "lat": 50.1,
            "lon": 8.1,
            "popup": "Baustelle A67",
            "tooltip": "Baustelle: Baustelle A67",
            "color": "orange",
        }
        route_0 = RouteOption(
            index=0,
            route=[(50.0, 8.0), (49.9, 8.6)],
            roads=["A5"],
            distance_meters=30000.0,
            duration_seconds=1500.0,
            markers=[closure_marker],
            counts=EventCounts(closures=1, warnings=0, roadworks=0),
            is_recommended=False,
        )
        route_1 = RouteOption(
            index=1,
            route=[(50.0, 8.0), (49.95, 8.7)],
            roads=["A67"],
            distance_meters=34500.0,
            duration_seconds=1800.0,
            markers=[roadwork_marker],
            counts=EventCounts(closures=0, warnings=0, roadworks=1),
            is_recommended=True,
        )
        search_route.return_value = RouteSearchResult(
            "Frankfurt",
            "Darmstadt",
            route_1.route,
            route_1.roads,
            route_1.markers,
            0,
            routes=[route_0, route_1],
            recommended_index=1,
        )

        # Initial search picks recommended route (Route 2)
        initial_response = self.client.post(
            "/search",
            data={"origin": "Frankfurt", "destination": "Darmstadt"},
        )
        self.assertEqual(initial_response.status_code, 200)
        self.assertIn(b"Routenvergleich (2 Optionen)", initial_response.data)
        self.assertIn(b"Empfohlen", initial_response.data)
        self.assertIn(b"Baustelle A67", initial_response.data)
        self.assertNotIn(b"Achtung: Auf Route", initial_response.data)
        self.assertEqual(create_map.call_args.args[0], [roadwork_marker])
        self.assertEqual(len(create_map.call_args.kwargs["alternative_routes"]), 1)

        # Switch to Route 1 (index 0) with closure — should reuse cached result
        switched_response = self.client.post(
            "/search",
            data={
                "origin": "Frankfurt",
                "destination": "Darmstadt",
                "selected_route": "0",
            },
        )
        self.assertEqual(switched_response.status_code, 200)
        search_route.assert_called_once_with("Frankfurt", "Darmstadt")
        self.assertIn(b"Achtung: Auf Route 1 liegt 1 Sperrung vor.", switched_response.data)
        self.assertIn(b"Alternative ohne Sperrung verf", switched_response.data)
        self.assertIn(b"Vollsperrung A5", switched_response.data)
        self.assertEqual(create_map.call_args.args[0], [closure_marker])

    @patch("src.app.create_map", return_value="<map></map>")
    @patch("src.app.search_route")
    def test_switching_routes_preserves_active_filters_and_uses_cache(
        self,
        search_route: Mock,
        create_map: Mock,
    ) -> None:
        closure_a5 = {
            "name": "Sperrung A5",
            "lat": 50.0,
            "lon": 8.0,
            "popup": "Vollsperrung A5",
            "tooltip": "Sperrung: Vollsperrung A5",
            "color": "darkred",
            "road_id": "A5",
            "service": "closure",
        }
        roadwork_a5 = {
            "name": "Baustelle A5",
            "lat": 50.05,
            "lon": 8.05,
            "popup": "Baustelle A5",
            "tooltip": "Baustelle: Baustelle A5",
            "color": "orange",
            "road_id": "A5",
            "service": "roadworks",
        }
        roadwork_a67 = {
            "name": "Baustelle A67",
            "lat": 50.1,
            "lon": 8.1,
            "popup": "Baustelle A67",
            "tooltip": "Baustelle: Baustelle A67",
            "color": "orange",
            "road_id": "A67",
            "service": "roadworks",
        }
        route_0 = RouteOption(
            index=0,
            route=[(50.0, 8.0), (49.9, 8.6)],
            roads=["A5"],
            distance_meters=30000.0,
            duration_seconds=1500.0,
            markers=[closure_a5, roadwork_a5],
            counts=EventCounts(closures=1, warnings=0, roadworks=1),
            is_recommended=False,
        )
        route_1 = RouteOption(
            index=1,
            route=[(50.0, 8.0), (49.95, 8.7)],
            roads=["A67"],
            distance_meters=34500.0,
            duration_seconds=1800.0,
            markers=[roadwork_a67],
            counts=EventCounts(closures=0, warnings=0, roadworks=1),
            is_recommended=True,
        )
        search_route.return_value = RouteSearchResult(
            "Frankfurt",
            "Darmstadt",
            route_1.route,
            route_1.roads,
            route_1.markers,
            0,
            routes=[route_0, route_1],
            recommended_index=1,
        )

        # Initial filtered search selects recommended route (Route 2)
        first = self.client.post(
            "/search",
            data={
                "origin": "Frankfurt",
                "destination": "Darmstadt",
                "motorways": "A5",
                "services": ["roadworks"],
                "filters_enabled": "true",
            },
        )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(create_map.call_args.args[0], [])
        self.assertIn(b"Keine Meldungen f", first.data)
        self.assertIn(b'<input type="hidden" name="motorways" value="A5">', first.data)
        self.assertIn(b'<input type="hidden" name="services" value="roadworks">', first.data)

        # Switching to Route 1 keeps the A5 + roadworks filter active
        switched = self.client.post(
            "/search",
            data={
                "origin": "Frankfurt",
                "destination": "Darmstadt",
                "selected_route": "0",
                "motorways": "A5",
                "services": ["roadworks"],
                "filters_enabled": "true",
            },
        )
        self.assertEqual(switched.status_code, 200)
        search_route.assert_called_once_with("Frankfurt", "Darmstadt")
        self.assertEqual(create_map.call_args.args[0], [roadwork_a5])
        self.assertIn(b"Baustelle A5", switched.data)
        self.assertNotIn(b"Vollsperrung A5", switched.data)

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

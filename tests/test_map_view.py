"""Tests for Folium map rendering with active and alternative routes."""

import unittest

from src.map_view import create_map


class TestMapView(unittest.TestCase):
    def test_create_map_renders_active_and_alternative_routes_with_markers(self) -> None:
        markers = [
            {
                "lat": 50.0,
                "lon": 8.05,
                "popup": "Baustelle<br>A5",
                "tooltip": "Baustelle: A5",
                "color": "orange",
            }
        ]
        active_route = [(50.0, 8.0), (50.0, 8.1)]
        alternative_routes = [
            {
                "coordinates": [(50.0, 8.0), (50.1, 8.1)],
                "tooltip": "Route 2 · 35,0 km · 28 Min. · 0 Meldungen",
            }
        ]

        html = create_map(
            markers,
            route=active_route,
            route_tooltip="Route 1 · 30,0 km · 24 Min. · 1 Meldungen",
            alternative_routes=alternative_routes,
        )

        self.assertIn("Route 1", html)
        self.assertIn("Route 2", html)
        self.assertIn("Baustelle: A5", html)
        self.assertIn("fitBounds", html)
        self.assertIn("#135bb5", html)
        self.assertIn("#64748b", html)


if __name__ == "__main__":
    unittest.main()

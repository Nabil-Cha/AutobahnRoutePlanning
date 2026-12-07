"""Folium / OpenStreetMap rendering helpers."""

import folium

from src.config import DEFAULT_MAP_CENTER, DEFAULT_MAP_ZOOM


def create_map(
    markers: list[dict],
    center: tuple[float, float] = DEFAULT_MAP_CENTER,
    zoom_start: int = DEFAULT_MAP_ZOOM,
    route: list[tuple[float, float]] | None = None,
    route_tooltip: str = "Berechnete Route",
    alternative_routes: list[dict[str, object]] | None = None,
) -> str:
    """Render an interactive Folium map with routes and markers as HTML."""
    motorway_map = folium.Map(
        location=list(center),
        tiles="OpenStreetMap",
        zoom_start=zoom_start,
    )

    bounds_points: list[tuple[float, float]] = []

    if alternative_routes:
        for alternative in alternative_routes:
            coords = alternative.get("coordinates")
            if not coords:
                continue
            folium.PolyLine(
                coords,
                color="#64748b",
                weight=4,
                opacity=0.65,
                dash_array="8, 6",
                tooltip=str(alternative.get("tooltip") or "Alternativroute"),
            ).add_to(motorway_map)
            bounds_points.extend(coords)

    if route:
        folium.PolyLine(
            route,
            color="#135bb5",
            weight=6,
            opacity=0.9,
            tooltip=route_tooltip,
        ).add_to(motorway_map)
        bounds_points.extend(route)

    for marker in markers:
        folium.Marker(
            location=[marker["lat"], marker["lon"]],
            popup=marker["popup"],
            tooltip=marker["tooltip"],
            icon=folium.Icon(color=marker["color"], icon=marker.get("icon", "info-sign")),
        ).add_to(motorway_map)

    if bounds_points:
        motorway_map.fit_bounds(bounds_points)

    return motorway_map.get_root().render()

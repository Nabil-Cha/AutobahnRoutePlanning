"""Folium / OpenStreetMap rendering helpers."""

import folium

from src.config import DEFAULT_MAP_CENTER, DEFAULT_MAP_ZOOM


def create_map(
    markers: list[dict],
    center: tuple[float, float] = DEFAULT_MAP_CENTER,
    zoom_start: int = DEFAULT_MAP_ZOOM,
    route: list[tuple[float, float]] | None = None,
) -> str:
    """Render an interactive Folium map with the given markers as HTML."""
    motorway_map = folium.Map(
        location=list(center),
        tiles="OpenStreetMap",
        zoom_start=zoom_start,
    )

    if route:
        folium.PolyLine(
            route,
            color="blue",
            weight=5,
            opacity=0.8,
            tooltip="Berechnete Route",
        ).add_to(motorway_map)

    for marker in markers:
        folium.Marker(
            location=[marker["lat"], marker["lon"]],
            popup=marker["popup"],
            tooltip=marker["tooltip"],
            icon=folium.Icon(color=marker["color"], icon=marker.get("icon", "info-sign")),
        ).add_to(motorway_map)

    if route:
        motorway_map.fit_bounds(route)

    return motorway_map.get_root().render()

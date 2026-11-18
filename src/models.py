"""Data models and cleaning helpers for Autobahn API responses."""

from dataclasses import dataclass


@dataclass(slots=True)
class MapMarker:
    """Normalized marker representation compatible with storage and map_view."""

    lat: float
    lon: float
    popup: str
    tooltip: str
    color: str = "red"
    name: str | None = None

    def to_dict(self) -> dict:
        """Convert the marker into a storage-compatible dictionary."""
        return {
            "name": self.name,
            "lat": self.lat,
            "lon": self.lon,
            "popup": self.popup,
            "tooltip": self.tooltip,
            "color": self.color,
        }

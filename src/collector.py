"""Snapshot collector orchestrating API fetch, cleaning, and SQLite storage."""

import html
import logging
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from src.api_client import AutobahnApiError, AutobahnClient
from src.storage import replace_markers

logger = logging.getLogger(__name__)

EVENT_SERVICES = {
    "roadworks": ("Baustelle", "orange"),
    "warning": ("Warnung", "red"),
    "closure": ("Sperrung", "darkred"),
}
MAX_CONCURRENT_REQUESTS = 8


@dataclass(frozen=True, slots=True)
class CollectionSummary:
    stored_count: int
    failed_requests: int


def event_to_marker(
    event: dict[str, object],
    road_id: str,
    service: str,
) -> dict[str, object] | None:
    coordinate = event.get("coordinate")
    if not isinstance(coordinate, dict):
        return None

    try:
        lat = float(coordinate["lat"])
        lon = float(coordinate["long"])
    except (KeyError, TypeError, ValueError):
        return None

    if not (
        math.isfinite(lat)
        and -90 <= lat <= 90
        and math.isfinite(lon)
        and -180 <= lon <= 180
    ):
        return None

    category, color = EVENT_SERVICES[service]
    title = str(event.get("title") or road_id)
    subtitle = event.get("subtitle")
    description = event.get("description")

    details = [category, title]
    if subtitle:
        details.append(str(subtitle))
    if isinstance(description, list):
        details.extend(str(line) for line in description if line)
    elif description:
        details.append(str(description))

    popup = "<br>".join(html.escape(line) for line in details)
    tooltip = html.escape(f"{category}: {title}")
    return {
        "name": title,
        "lat": lat,
        "lon": lon,
        "popup": popup,
        "tooltip": tooltip,
        "color": color,
        "service": service,
        "category": category,
    }


def collect_once() -> CollectionSummary:
    """Fetch current Autobahn data, clean it, and persist it to storage.

    Returns the number of stored records and failed API requests.
    """
    client = AutobahnClient()
    roads = client.list_roads()
    tasks = [
        (road_id, service)
        for road_id in roads
        for service in EVENT_SERVICES
    ]

    def fetch_events(
        task: tuple[str, str],
    ) -> tuple[str, str, list[dict[str, object]], str | None]:
        road_id, service = task
        try:
            return road_id, service, client.list_service(road_id, service), None
        except AutobahnApiError as error:
            return road_id, service, [], str(error)

    markers = []
    errors = []
    with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_REQUESTS) as executor:
        for road_id, service, events, error in executor.map(fetch_events, tasks):
            if error is not None:
                errors.append(error)
                continue
            markers.extend(
                marker
                for event in events
                if (marker := event_to_marker(event, road_id, service)) is not None
            )

    if errors:
        logger.warning(
            "%s von %s Autobahn-API-Abfragen fehlgeschlagen. Beispiele: %s",
            len(errors),
            len(tasks),
            "; ".join(errors[:3]),
        )
        if len(errors) == len(tasks):
            raise AutobahnApiError(
                f"Alle {len(tasks)} Autobahn-API-Abfragen sind fehlgeschlagen."
            )

    return CollectionSummary(
        stored_count=replace_markers(markers),
        failed_requests=len(errors),
    )

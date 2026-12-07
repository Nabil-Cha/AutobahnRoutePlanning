"""Collect Autobahn events once or periodically and save them in SQLite."""

import argparse
import html
import logging
import math
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from src.api_client import AutobahnApiError, AutobahnClient
from src.config import COLLECTION_INTERVAL_SECONDS
from src.models import MapMarker
from src.storage import ServiceSnapshot, SnapshotEvent, save_snapshots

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


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def _clean_event(event: dict[str, object], road: str, service: str) -> SnapshotEvent | None:
    coordinate = event.get("coordinate")
    if not isinstance(coordinate, dict):
        return None
    try:
        lat = float(coordinate["lat"])
        lon = float(coordinate["long"])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if not (
        math.isfinite(lat) and -90 <= lat <= 90
        and math.isfinite(lon) and -180 <= lon <= 180
    ):
        return None

    label, color = EVENT_SERVICES[service]
    title = _text(event.get("title")) or road
    subtitle = _text(event.get("subtitle"))
    description = event.get("description")
    lines = description if isinstance(description, list) else [description]
    details = [text for line in lines if (text := _text(line))]

    popup_lines = [label, title, subtitle, *details]
    marker = MapMarker(
        name=title,
        lat=lat,
        lon=lon,
        popup="<br>".join(html.escape(line) for line in popup_lines if line),
        tooltip=html.escape(f"{label}: {title}"),
        color=color,
    )
    return SnapshotEvent(
        marker=marker,
        external_id=_text(event.get("identifier")) or None,
        subtitle=subtitle,
        description="\n".join(details),
        start_timestamp=_text(event.get("startTimestamp")) or None,
    )


def event_to_marker(event: dict[str, object], road_id: str, service: str) -> dict | None:
    """The route search uses the same conversion as the collector."""
    cleaned = _clean_event(event, road_id, service)
    return cleaned.marker.to_dict() if cleaned is not None else None


def collect_once(db_path: Path | None = None) -> CollectionSummary:
    client = AutobahnClient()
    roads = list(dict.fromkeys(client.list_roads()))
    if not roads:
        raise AutobahnApiError("Die API hat keine Autobahnen geliefert.")

    snapshots = []
    errors = []
    with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_REQUESTS) as executor:
        requests = {
            executor.submit(client.list_service, road, category): (road, category)
            for road in roads
            for category in EVENT_SERVICES
        }
        for future, (road, category) in requests.items():
            try:
                raw_events = future.result()
            except AutobahnApiError as error:
                errors.append(f"{road}/{category}: {error}")
                continue

            events = [
                cleaned for event in raw_events
                if (cleaned := _clean_event(event, road, category)) is not None
            ]
            snapshots.append(ServiceSnapshot(road, category, len(raw_events), events))

    if errors:
        logger.warning(
            "%s von %s API-Abfragen fehlgeschlagen: %s",
            len(errors), len(requests), "; ".join(errors[:3]),
        )
    if not snapshots:
        raise AutobahnApiError("Alle Autobahn-Abfragen sind fehlgeschlagen.")

    return CollectionSummary(
        stored_count=save_snapshots(snapshots, db_path),
        failed_requests=len(errors),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verkehrsmeldungen in SQLite speichern.")
    parser.add_argument("--once", action="store_true", help="Genau einen Sammellauf ausführen.")
    args = parser.parse_args(argv)
    if not args.once and COLLECTION_INTERVAL_SECONDS <= 0:
        parser.error("COLLECTION_INTERVAL_SECONDS muss größer als 0 sein.")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        while True:
            try:
                result = collect_once()
            except (AutobahnApiError, sqlite3.Error, OSError) as error:
                logger.error("Sammlung fehlgeschlagen: %s", error)
                if args.once:
                    return 1
            else:
                logger.info(
                    "%s Ereignisse gespeichert, %s Abfragen fehlgeschlagen.",
                    result.stored_count, result.failed_requests,
                )
                if args.once:
                    return 0
            time.sleep(COLLECTION_INTERVAL_SECONDS)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())

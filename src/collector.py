"""Collect Autobahn events once or periodically and save them in SQLite."""

import argparse
import logging
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from src.api_client import AutobahnApiError, AutobahnClient
from src.config import COLLECTION_INTERVAL_SECONDS
from src.models import EVENT_SERVICES, normalize_road, parse_event
from src.storage import ServiceSnapshot, SnapshotEvent, save_snapshots

logger = logging.getLogger(__name__)

MAX_CONCURRENT_REQUESTS = 8


@dataclass(frozen=True, slots=True)
class CollectionSummary:
    stored_count: int
    failed_requests: int


def event_to_marker(event: dict[str, object], road_id: str, service: str) -> dict | None:
    """The route search uses the same conversion as the collector."""
    cleaned = parse_event(event, road_id, service)
    if cleaned is None:
        return None
    marker = cleaned.to_marker_dict()
    marker["road_id"] = cleaned.road
    marker["service"] = cleaned.category
    return marker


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
                SnapshotEvent.from_event(cleaned) for event in raw_events
                if (cleaned := parse_event(event, road, category)) is not None
            ]
            snapshots.append(ServiceSnapshot(normalize_road(road), category, len(raw_events), events))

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

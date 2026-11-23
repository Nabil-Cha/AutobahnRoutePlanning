import argparse
import json
from pathlib import Path

from src.events import EventStore, TrafficEvent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("category")
    parser.add_argument("file", type=Path)
    args = parser.parse_args()

    items = json.loads(args.file.read_text(encoding="utf-8-sig"))

    if not isinstance(items, list):
        parser.error("Die JSON-Datei muss eine Liste enthalten.")

    events = []
    for position, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            parser.error(f"Eintrag {position} ist kein JSON-Objekt.")

        if item.get("category", args.category) != args.category:
            parser.error(f"Eintrag {position} gehört zu einer anderen Kategorie.")

        try:
            events.append(TrafficEvent.from_dict(item))
        except (KeyError, TypeError, ValueError) as error:
            parser.error(f"Eintrag {position} ist ungültig: {error}")

    store = EventStore()
    snapshot_id = store.save_snapshot(args.category, events)
    print(f"Snapshot {snapshot_id}: {len(events)} Ereignisse gespeichert.")


if __name__ == "__main__":
    main()
import requests

from api_client import get_roads, get_warnings, get_closures, get_roadworks
from models import clean_warnings, clean_closures, clean_roadworks
from storage import replace_all_events


def collect_all():
    """Alle Autobahnen einmal laden und alle drei Ereignisarten abfragen."""
    with requests.Session() as session:
        roads = get_roads(session=session)
        print(f"{len(roads)} Autobahnen gefunden.")
        raw_warnings = get_warnings(roads=roads, session=session)
        raw_closures = get_closures(roads=roads, session=session)
        raw_roadworks = get_roadworks(roads=roads, session=session)

    warnings = clean_warnings(raw_warnings)
    closures = clean_closures(raw_closures)
    roadworks = clean_roadworks(raw_roadworks)

    # Wenn die API Einträge liefert, aber keiner verwertbar ist,
    # behalten wir vorsichtshalber die bisherigen Daten.
    for name, raw, cleaned in (
        ("warning", raw_warnings, warnings),
        ("closure", raw_closures, closures),
        ("roadwork", raw_roadworks, roadworks),
    ):
        if raw and not cleaned:
            raise ValueError(f"{name}: alle gelieferten Einträge waren ungültig.")

    return {"warning": warnings, "closure": closures, "roadwork": roadworks}


def main():
    try:
        data = collect_all()
        counts = replace_all_events(data)
    except (requests.RequestException, ValueError, OSError) as error:
        print(f"Sammlung fehlgeschlagen: {error}")
        print("Bisherige Verkehrsmeldungen bleiben erhalten.")
        raise SystemExit(1)

    for category, count in counts.items():
        print(f"{category}: {count} Einträge in SQLite gespeichert.")


if __name__ == "__main__":
    main()

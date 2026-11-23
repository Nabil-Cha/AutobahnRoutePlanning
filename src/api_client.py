import requests

from config import BASE_URL, TIMEOUT_SECONDS


# API-Pfad und JSON-Schlüssel unterscheiden sich je nach Ereignistyp.
SERVICES = {
    "warning": ("warning", "warning"),
    "closure": ("closure", "closure"),
    "roadwork": ("roadworks", "roadworks"),
}


def get_roads(session=None):
    client = session or requests
    response = client.get(f"{BASE_URL}/", timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    data = response.json()
    roads = data.get("roads") if isinstance(data, dict) else None
    if not isinstance(roads, list) or not roads or not all(isinstance(r, str) for r in roads):
        raise ValueError("Die API hat keine gültigen Autobahnen geliefert.")
    return list(dict.fromkeys(roads))


def get_events(category, roads=None, session=None):
    """Ruft alle Ereignisse einer Kategorie vollständig ab."""
    if category not in SERVICES:
        raise ValueError(f"Unbekannte Kategorie: {category}")

    path, response_key = SERVICES[category]
    client = session or requests
    roads = roads if roads is not None else get_roads(session=client)
    events = []

    for index, road in enumerate(roads, 1):
        response = client.get(
            f"{BASE_URL}/{road}/services/{path}",
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()

        if response.status_code == 204:
            items = []
        else:
            data = response.json()
            items = data.get(response_key) if isinstance(data, dict) else None
            if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
                raise ValueError(f"Ungültige {category}-Antwort für {road}.")

        events.extend({**item, "road": road} for item in items)
        print(f"[{index}/{len(roads)}] {road}: {len(items)} {category}")

    return events


def get_warnings(roads=None, session=None):
    return get_events("warning", roads=roads, session=session)


def get_closures(roads=None, session=None):
    return get_events("closure", roads=roads, session=session)


def get_roadworks(roads=None, session=None):
    return get_events("roadwork", roads=roads, session=session)

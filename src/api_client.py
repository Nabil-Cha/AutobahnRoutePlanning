import requests

from config import BASE_URL, TIMEOUT_SECONDS


def get_roads():
    response = requests.get(
        f"{BASE_URL}/",
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    data = response.json()
    roads = data.get("roads") if isinstance(data, dict) else None

    if not isinstance(roads, list) or not all(
        isinstance(road, str) for road in roads
    ):
        raise ValueError("Die API enthält keine gültige Autobahnliste.")

    return roads


def get_roadworks():
    roads = get_roads()
    all_roadworks = []

    for road in roads:
        response = requests.get(
            f"{BASE_URL}/{road}/services/roadworks",
            timeout=TIMEOUT_SECONDS,
        )

        if response.status_code == 204:
            continue

        response.raise_for_status()
        data = response.json()
        roadworks = data.get("roadworks") if isinstance(data, dict) else None

        if not isinstance(roadworks, list):
            raise ValueError(f"Ungültige Baustellen-Antwort für {road}.")

        for roadwork in roadworks:
            if not isinstance(roadwork, dict):
                raise ValueError(f"Ungültiger Baustelleneintrag für {road}.")

            all_roadworks.append({**roadwork, "road": road})

    return all_roadworks


def get_warnings():
    roads = get_roads()

    if not roads:
        raise ValueError("Die API hat eine leere Autobahnliste geliefert.")

    all_warnings = []

    for road in roads:
        print(f"Lade Warnmeldungen für {road} ...")

        response = requests.get(
            f"{BASE_URL}/{road}/services/warnings",
            timeout=TIMEOUT_SECONDS,
        )

        if response.status_code == 204:
            continue

        response.raise_for_status()
        data = response.json()
        warnings = data.get("warning") if isinstance(data, dict) else None

        if not isinstance(warnings, list):
            raise ValueError(f"Ungültige Warnmeldungs-Antwort für {road}.")

        for warning in warnings:
            if not isinstance(warning, dict):
                raise ValueError(f"Ungültiger Warnungseintrag für {road}.")

            all_warnings.append({**warning, "road": road})

    return all_warnings
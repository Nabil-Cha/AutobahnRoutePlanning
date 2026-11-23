
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import requests

from src.api_client import AutobahnApiError, AutobahnClient
from src.collector import EVENT_SERVICES, event_to_marker
from src.config import API_TIMEOUT_SECONDS

GEOCODING_URL = "https://nominatim.openstreetmap.org/search"
ROUTING_URL = "https://router.project-osrm.org/route/v1/driving"
GEOCODING_USER_AGENT = "AutobahnMap/1.0 (Autobahn traffic route search)"
ROUTE_MATCH_TOLERANCE_METERS = 50
MOTORWAY_PATTERN = re.compile(r"\bA\s?(\d{1,3})\b", re.IGNORECASE)
_GEOCODING_LOCK = threading.Lock()
_LAST_GEOCODING_REQUEST = 0.0


class RouteSearchError(Exception):
    """Raised when a location, route, or route event lookup cannot be completed."""


@dataclass(frozen=True, slots=True)
class RouteSearchResult:
    origin: str
    destination: str
    route: list[tuple[float, float]]
    roads: list[str]
    markers: list[dict[str, object]]
    failed_requests: int


def _get_json(url: str, **kwargs: object) -> dict[str, object] | list[object]:
    try:
        response = requests.get(url, timeout=API_TIMEOUT_SECONDS, **kwargs)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as error:
        raise RouteSearchError(
            f"Externer Routing-Dienst nicht erreichbar: {error}"
        ) from error
    except ValueError as error:
        raise RouteSearchError("Ein Routing-Dienst lieferte ungültige Daten.") from error

    if not isinstance(payload, (dict, list)):
        raise RouteSearchError(
            "Ein Routing-Dienst lieferte ein ungültiges Datenformat."
        )
    return payload


def _geocode(place: str) -> tuple[float, float]:
    global _LAST_GEOCODING_REQUEST
    with _GEOCODING_LOCK:
        elapsed = time.monotonic() - _LAST_GEOCODING_REQUEST
        if _LAST_GEOCODING_REQUEST and elapsed < 1:
            time.sleep(1 - elapsed)
        _LAST_GEOCODING_REQUEST = time.monotonic()
        payload = _get_json(
            GEOCODING_URL,
            params={
                "q": place,
                "format": "jsonv2",
                "limit": 1,
                "countrycodes": "de",
            },
            headers={"User-Agent": GEOCODING_USER_AGENT},
        )
    if not isinstance(payload, list) or not payload:
        raise RouteSearchError(f"Der Ort „{place}“ wurde nicht gefunden.")

    location = payload[0]
    if not isinstance(location, dict):
        raise RouteSearchError(
            f"Für „{place}“ wurden ungültige Koordinaten geliefert."
        )
    try:
        latitude = float(location["lat"])
        longitude = float(location["lon"])
    except (KeyError, TypeError, ValueError) as error:
        raise RouteSearchError(f"Für „{place}“ fehlen gültige Koordinaten.") from error

    if not (
        math.isfinite(latitude)
        and -90 <= latitude <= 90
        and math.isfinite(longitude)
        and -180 <= longitude <= 180
    ):
        raise RouteSearchError(f"Für „{place}“ liegen ungültige Koordinaten vor.")
    return latitude, longitude


def _route_between(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> tuple[list[tuple[float, float]], list[str]]:
    origin_lat, origin_lon = origin
    destination_lat, destination_lon = destination
    payload = _get_json(
        f"{ROUTING_URL}/{origin_lon},{origin_lat};{destination_lon},{destination_lat}",
        params={"overview": "full", "geometries": "geojson", "steps": "true"},
    )
    if not isinstance(payload, dict) or payload.get("code") != "Ok":
        raise RouteSearchError("Für diese Orte konnte keine Fahrroute berechnet werden.")

    routes = payload.get("routes")
    if not isinstance(routes, list) or not routes or not isinstance(routes[0], dict):
        raise RouteSearchError("Der Routing-Dienst lieferte keine Route.")

    geometry = routes[0].get("geometry")
    coordinates = geometry.get("coordinates") if isinstance(geometry, dict) else None
    if not isinstance(coordinates, list) or not coordinates:
        raise RouteSearchError("Die Route enthält keinen gültigen Kartenverlauf.")
    route = []
    for coordinate in coordinates:
        if (
            not isinstance(coordinate, list)
            or len(coordinate) < 2
            or not isinstance(coordinate[0], (int, float))
            or not isinstance(coordinate[1], (int, float))
            or not math.isfinite(coordinate[0])
            or not math.isfinite(coordinate[1])
            or not -180 <= coordinate[0] <= 180
            or not -90 <= coordinate[1] <= 90
        ):
            raise RouteSearchError("Die Route enthält ungültige Koordinaten.")
        route.append((float(coordinate[1]), float(coordinate[0])))
    if len(route) < 2:
        raise RouteSearchError("Die Route enthält keinen gültigen Kartenverlauf.")

    roads = set()
    legs = routes[0].get("legs")
    if isinstance(legs, list):
        for leg in legs:
            if not isinstance(leg, dict):
                continue
            steps = leg.get("steps")
            if not isinstance(steps, list):
                continue
            for step in steps:
                if not isinstance(step, dict):
                    continue
                road_names = (step.get("name"), step.get("ref"))
                for road_name in road_names:
                    if isinstance(road_name, str):
                        roads.update(
                            f"A{match.group(1)}"
                            for match in MOTORWAY_PATTERN.finditer(road_name)
                        )
    return route, sorted(roads, key=lambda road: int(road[1:]))


def _distance_to_route_meters(
    point: tuple[float, float],
    route: list[tuple[float, float]],
) -> float:
    latitude, longitude = point
    cos_latitude = math.cos(math.radians(latitude))
    point_x = math.radians(longitude) * cos_latitude * 6_371_000
    point_y = math.radians(latitude) * 6_371_000
    minimum_distance = math.inf

    for start, end in zip(route, route[1:]):
        start_lat, start_lon = start
        end_lat, end_lon = end
        start_x = math.radians(start_lon) * cos_latitude * 6_371_000
        start_y = math.radians(start_lat) * 6_371_000
        end_x = math.radians(end_lon) * cos_latitude * 6_371_000
        end_y = math.radians(end_lat) * 6_371_000
        segment_x = end_x - start_x
        segment_y = end_y - start_y
        segment_length_squared = segment_x**2 + segment_y**2
        if segment_length_squared == 0:
            ratio = 0.0
        else:
            ratio = max(
                0.0,
                min(
                    1.0,
                    ((point_x - start_x) * segment_x + (point_y - start_y) * segment_y)
                    / segment_length_squared,
                ),
            )
        distance = math.hypot(
            point_x - (start_x + ratio * segment_x),
            point_y - (start_y + ratio * segment_y),
        )
        minimum_distance = min(minimum_distance, distance)

    return minimum_distance


def search_route(origin: str, destination: str) -> RouteSearchResult:
    """Calculate a route and fetch events matched to its recognized motorways."""
    origin_coordinates = _geocode(origin)
    destination_coordinates = _geocode(destination)
    route, roads = _route_between(origin_coordinates, destination_coordinates)

    if not roads:
        return RouteSearchResult(origin, destination, route, [], [], 0)

    client = AutobahnClient()
    tasks = [(road, service) for road in roads for service in EVENT_SERVICES]

    def fetch(task: tuple[str, str]) -> tuple[str, str, list[dict[str, object]]]:
        road, service = task
        return road, service, client.list_service(road, service)

    markers = []
    errors = []
    with ThreadPoolExecutor(max_workers=min(8, len(tasks))) as executor:
        futures = [executor.submit(fetch, task) for task in tasks]
        for task, future in zip(tasks, futures):
            try:
                road, service, events = future.result()
            except AutobahnApiError as error:
                errors.append(str(error))
                continue
            for event in events:
                marker = event_to_marker(event, road, service)
                if marker is not None and _distance_to_route_meters(
                    (float(marker["lat"]), float(marker["lon"])),
                    route,
                ) <= ROUTE_MATCH_TOLERANCE_METERS:
                    markers.append(marker)

    if errors and len(errors) == len(tasks):
        raise RouteSearchError("Autobahn-Meldungen konnten nicht abgerufen werden.")
    return RouteSearchResult(
        origin,
        destination,
        route,
        roads,
        markers,
        len(errors),
    )

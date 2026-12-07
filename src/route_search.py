
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace

import requests

from src.api_client import AutobahnApiError, AutobahnClient
from src.collector import EVENT_SERVICES, event_to_marker
from src.config import API_TIMEOUT_SECONDS

GEOCODING_URL = "https://nominatim.openstreetmap.org/search"
ROUTING_URL = "https://router.project-osrm.org/route/v1/driving"
GEOCODING_USER_AGENT = "AutobahnMap/1.0 (Autobahn traffic route search)"
ROUTE_MATCH_TOLERANCE_METERS = 50
MAX_ALTERNATIVE_ROUTES = 3
MOTORWAY_PATTERN = re.compile(r"\bA\s?(\d{1,3})\b", re.IGNORECASE)
_GEOCODING_LOCK = threading.Lock()
_LAST_GEOCODING_REQUEST = 0.0


class RouteSearchError(Exception):
    """Raised when a location, route, or route event lookup cannot be completed."""


def format_distance(distance_meters: float) -> str:
    """Format a distance in meters as a German kilometer label."""
    return f"{distance_meters / 1000:.1f}".replace(".", ",") + " km"


def format_duration(duration_seconds: float) -> str:
    """Format a duration in seconds as a concise German time label."""
    if duration_seconds <= 0:
        return "0 Min."
    total_minutes = max(1, round(duration_seconds / 60))
    hours, minutes = divmod(total_minutes, 60)
    if hours == 0:
        return f"{minutes} Min."
    if minutes == 0:
        return f"{hours} Std."
    return f"{hours} Std. {minutes} Min."


@dataclass(frozen=True, slots=True)
class EventCounts:
    """Counts of Autobahn events matched to a single route by category."""

    closures: int = 0
    warnings: int = 0
    roadworks: int = 0

    @property
    def total(self) -> int:
        return self.closures + self.warnings + self.roadworks


@dataclass(frozen=True, slots=True)
class RouteOption:
    """One calculated driving route together with its matched Autobahn events."""

    index: int
    route: list[tuple[float, float]]
    roads: list[str]
    distance_meters: float
    duration_seconds: float
    markers: list[dict[str, object]]
    counts: EventCounts
    is_recommended: bool = False

    @property
    def label(self) -> str:
        return f"Route {self.index + 1}"

    @property
    def distance_label(self) -> str:
        return format_distance(self.distance_meters)

    @property
    def duration_label(self) -> str:
        return format_duration(self.duration_seconds)

    @property
    def has_closures(self) -> bool:
        return self.counts.closures > 0


@dataclass(frozen=True, slots=True)
class _ParsedRoute:
    route: list[tuple[float, float]]
    roads: list[str]
    distance_meters: float
    duration_seconds: float


@dataclass(frozen=True, slots=True)
class RouteSearchResult:
    origin: str
    destination: str
    route: list[tuple[float, float]]
    roads: list[str]
    markers: list[dict[str, object]]
    failed_requests: int
    routes: list[RouteOption] = field(default_factory=list)
    recommended_index: int = 0

    def get_route(self, selected_index: int | None = None) -> RouteOption | None:
        """Return the requested route option or fall back to the recommended one."""
        if not self.routes:
            return None
        if selected_index is not None and 0 <= selected_index < len(self.routes):
            return self.routes[selected_index]
        if 0 <= self.recommended_index < len(self.routes):
            return self.routes[self.recommended_index]
        return self.routes[0]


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


def _parse_non_negative_number(value: object, field_name: str) -> float:
    if value is None:
        return 0.0
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value < 0
    ):
        raise RouteSearchError(
            f"Der Routing-Dienst lieferte einen ungültigen Wert für {field_name}."
        )
    return float(value)


def _parse_route_entry(raw_route: object) -> _ParsedRoute:
    if not isinstance(raw_route, dict):
        raise RouteSearchError("Der Routing-Dienst lieferte keine gültige Route.")

    geometry = raw_route.get("geometry")
    coordinates = geometry.get("coordinates") if isinstance(geometry, dict) else None
    if not isinstance(coordinates, list) or not coordinates:
        raise RouteSearchError("Die Route enthält keinen gültigen Kartenverlauf.")

    route: list[tuple[float, float]] = []
    for coordinate in coordinates:
        if (
            not isinstance(coordinate, list)
            or len(coordinate) < 2
            or isinstance(coordinate[0], bool)
            or isinstance(coordinate[1], bool)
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

    roads: set[str] = set()
    legs = raw_route.get("legs")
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
                for road_name in (step.get("name"), step.get("ref")):
                    if isinstance(road_name, str):
                        roads.update(
                            f"A{match.group(1)}"
                            for match in MOTORWAY_PATTERN.finditer(road_name)
                        )

    distance_meters = _parse_non_negative_number(raw_route.get("distance"), "distance")
    duration_seconds = _parse_non_negative_number(raw_route.get("duration"), "duration")
    return _ParsedRoute(
        route=route,
        roads=sorted(roads, key=lambda road: int(road[1:])),
        distance_meters=distance_meters,
        duration_seconds=duration_seconds,
    )


def _routes_between(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> list[_ParsedRoute]:
    origin_lat, origin_lon = origin
    destination_lat, destination_lon = destination
    payload = _get_json(
        f"{ROUTING_URL}/{origin_lon},{origin_lat};{destination_lon},{destination_lat}",
        params={
            "overview": "full",
            "geometries": "geojson",
            "steps": "true",
            "alternatives": "true",
        },
    )
    if not isinstance(payload, dict) or payload.get("code") != "Ok":
        raise RouteSearchError("Für diese Orte konnte keine Fahrroute berechnet werden.")

    routes = payload.get("routes")
    if not isinstance(routes, list) or not routes:
        raise RouteSearchError("Der Routing-Dienst lieferte keine Route.")

    return [_parse_route_entry(raw_route) for raw_route in routes[:MAX_ALTERNATIVE_ROUTES]]


def _route_between(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> tuple[list[tuple[float, float]], list[str]]:
    first = _routes_between(origin, destination)[0]
    return first.route, first.roads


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


def _route_rank_key(
    option: RouteOption,
) -> tuple[int, int, int, float, float, int]:
    """Rank routes: fewest closures -> fewest warnings -> fewest roadworks -> fastest."""
    return (
        option.counts.closures,
        option.counts.warnings,
        option.counts.roadworks,
        option.duration_seconds,
        option.distance_meters,
        option.index,
    )


def _match_route_markers(
    parsed: _ParsedRoute,
    markers_by_road_service: dict[tuple[str, str], list[dict[str, object]]],
) -> tuple[list[dict[str, object]], EventCounts]:
    matched: list[dict[str, object]] = []
    seen_keys: set[tuple[object, object, object, object]] = set()
    counts_by_service = {"closure": 0, "warning": 0, "roadworks": 0}

    for road in parsed.roads:
        for service in EVENT_SERVICES:
            for marker in markers_by_road_service.get((road, service), ()):
                if _distance_to_route_meters(
                    (float(marker["lat"]), float(marker["lon"])),
                    parsed.route,
                ) > ROUTE_MATCH_TOLERANCE_METERS:
                    continue
                dedupe_key = (
                    marker["lat"],
                    marker["lon"],
                    marker["tooltip"],
                    marker["popup"],
                )
                if dedupe_key in seen_keys:
                    continue
                seen_keys.add(dedupe_key)
                matched.append(marker)
                if service in counts_by_service:
                    counts_by_service[service] += 1

    counts = EventCounts(
        closures=counts_by_service["closure"],
        warnings=counts_by_service["warning"],
        roadworks=counts_by_service["roadworks"],
    )
    return matched, counts


def search_route(origin: str, destination: str) -> RouteSearchResult:
    """Calculate route options and fetch events matched to their motorways."""
    origin_coordinates = _geocode(origin)
    destination_coordinates = _geocode(destination)
    parsed_routes = _routes_between(origin_coordinates, destination_coordinates)

    all_roads = sorted(
        {road for parsed in parsed_routes for road in parsed.roads},
        key=lambda road: int(road[1:]),
    )
    markers_by_road_service: dict[tuple[str, str], list[dict[str, object]]] = {}
    errors: list[str] = []

    if all_roads:
        client = AutobahnClient()
        tasks = [(road, service) for road in all_roads for service in EVENT_SERVICES]

        def fetch(task: tuple[str, str]) -> tuple[str, str, list[dict[str, object]]]:
            road, service = task
            return road, service, client.list_service(road, service)

        with ThreadPoolExecutor(max_workers=min(8, len(tasks))) as executor:
            futures = [executor.submit(fetch, task) for task in tasks]
            for future in futures:
                try:
                    road, service, events = future.result()
                except AutobahnApiError as error:
                    errors.append(str(error))
                    continue
                converted = [
                    marker
                    for event in events
                    if (marker := event_to_marker(event, road, service)) is not None
                ]
                markers_by_road_service[(road, service)] = converted

        if errors and len(errors) == len(tasks):
            raise RouteSearchError("Autobahn-Meldungen konnten nicht abgerufen werden.")

    options: list[RouteOption] = []
    for index, parsed in enumerate(parsed_routes):
        matched_markers, counts = _match_route_markers(parsed, markers_by_road_service)
        options.append(
            RouteOption(
                index=index,
                route=parsed.route,
                roads=parsed.roads,
                distance_meters=parsed.distance_meters,
                duration_seconds=parsed.duration_seconds,
                markers=matched_markers,
                counts=counts,
            )
        )

    recommended_index = min(
        range(len(options)),
        key=lambda idx: _route_rank_key(options[idx]),
    )
    options[recommended_index] = replace(options[recommended_index], is_recommended=True)
    recommended = options[recommended_index]

    return RouteSearchResult(
        origin=origin,
        destination=destination,
        route=recommended.route,
        roads=recommended.roads,
        markers=recommended.markers,
        failed_requests=len(errors),
        routes=options,
        recommended_index=recommended_index,
    )

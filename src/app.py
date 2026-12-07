"""Flask application entry point for the Autobahn-Map web UI."""

import threading
import time

from flask import Flask, render_template, request

from src.config import APP_HOST, APP_PORT
from src.map_view import create_map
from src.models import EVENT_SERVICES, normalize_road
from src.route_search import RouteOption, RouteSearchError, RouteSearchResult, search_route

ROUTE_CACHE_TTL_SECONDS = 300.0
ROUTE_CACHE_MAX_ENTRIES = 20


def _parse_selected_route(raw_value: str | None) -> int | None:
    if not raw_value:
        return None
    try:
        value = int(raw_value)
    except ValueError:
        return None
    return value if value >= 0 else None


def _build_route_tooltip(option: RouteOption) -> str:
    return (
        f"{option.label} · {option.distance_label} · "
        f"{option.duration_label} · {option.counts.total} Meldungen"
    )


def _build_closure_warning(
    active_route: RouteOption | None,
    all_routes: list[RouteOption],
) -> str | None:
    if active_route is None or not active_route.has_closures:
        return None

    closures = active_route.counts.closures
    noun = "1 Sperrung" if closures == 1 else f"{closures} Sperrungen"
    verb = "liegt" if closures == 1 else "liegen"
    warning = f"Achtung: Auf {active_route.label} {verb} {noun} vor."

    alternatives_with_fewer = [
        option
        for option in all_routes
        if option.index != active_route.index
        and option.counts.closures < closures
    ]
    if alternatives_with_fewer:
        best_alt = min(
            alternatives_with_fewer,
            key=lambda option: (
                option.counts.closures,
                option.counts.warnings,
                option.counts.roadworks,
                option.duration_seconds,
                option.index,
            ),
        )
        if best_alt.counts.closures == 0:
            warning += f" Alternative ohne Sperrung verfügbar: {best_alt.label}."
        else:
            warning += f" Weniger Sperrungen auf {best_alt.label}."
    return warning


def _filter_markers(
    markers: list[dict],
    selected_roads: set[str],
    selected_services: set[str],
    filters_enabled: bool,
) -> list[dict]:
    if not filters_enabled and not selected_roads:
        return list(markers)
    return [
        marker
        for marker in markers
        if (
            not selected_roads
            or normalize_road(str(marker.get("road_id", ""))) in selected_roads
        )
        and (
            not filters_enabled
            or str(marker.get("service", "")) in selected_services
        )
    ]


def create_app() -> Flask:
    """Create and configure the Flask application."""
    flask_app = Flask(__name__, template_folder="views")
    route_cache: dict[tuple[str, str], tuple[float, RouteSearchResult]] = {}
    cache_lock = threading.Lock()

    def _get_cached_result(origin: str, destination: str) -> RouteSearchResult | None:
        key = (origin.casefold(), destination.casefold())
        now = time.monotonic()
        with cache_lock:
            entry = route_cache.get(key)
            if entry is None:
                return None
            cached_at, result = entry
            if now - cached_at > ROUTE_CACHE_TTL_SECONDS:
                route_cache.pop(key, None)
                return None
            return result

    def _store_cached_result(
        origin: str,
        destination: str,
        result: RouteSearchResult,
    ) -> None:
        key = (origin.casefold(), destination.casefold())
        now = time.monotonic()
        with cache_lock:
            expired = [
                cache_key
                for cache_key, (cached_at, _) in route_cache.items()
                if now - cached_at > ROUTE_CACHE_TTL_SECONDS
            ]
            for cache_key in expired:
                route_cache.pop(cache_key, None)
            if key not in route_cache and len(route_cache) >= ROUTE_CACHE_MAX_ENTRIES:
                oldest_key = next(iter(route_cache))
                route_cache.pop(oldest_key, None)
            route_cache[key] = (now, result)

    @flask_app.route("/")
    def autobahn():
        map_html = create_map([])

        return render_template(
            "index.html",
            map_html=map_html,
            origin="",
            destination="",
            search_error=None,
            route_result=None,
            route_status=None,
            event_services=EVENT_SERVICES,
            selected_motorways="",
            selected_services=set(EVENT_SERVICES),
            markers=[],
            active_route=None,
            active_markers=[],
            closure_warning=None,
            alternative_count=0,
        )

    @flask_app.route("/search", methods=["POST"])
    def search():
        origin = request.form.get("origin", "").strip()
        destination = request.form.get("destination", "").strip()
        selected_index = _parse_selected_route(request.form.get("selected_route"))
        search_error = None
        route_result: RouteSearchResult | None = None
        active_route: RouteOption | None = None
        route_status = None
        selected_motorways = request.form.get("motorways", "").strip()
        selected_roads = {
            normalized
            for road in selected_motorways.split(",")
            if (normalized := normalize_road(road))
        }
        filters_enabled = request.form.get("filters_enabled") == "true"
        selected_services = (
            set(request.form.getlist("services"))
            if filters_enabled
            else set(EVENT_SERVICES)
        )
        selected_services &= set(EVENT_SERVICES)
        closure_warning = None
        active_markers: list[dict] = []
        route_coordinates = None
        alternative_routes: list[dict[str, object]] = []
        route_tooltip = "Berechnete Route"

        if not origin or not destination:
            search_error = "Bitte Start und Ziel eingeben."
        else:
            try:
                if selected_index is not None:
                    route_result = _get_cached_result(origin, destination)
                if route_result is None:
                    route_result = search_route(origin, destination)
                    _store_cached_result(origin, destination, route_result)

                active_route = route_result.get_route(selected_index)
                if active_route is not None:
                    raw_markers = list(active_route.markers)
                    route_coordinates = active_route.route
                    active_roads = active_route.roads
                    route_tooltip = _build_route_tooltip(active_route)
                    alternative_routes = [
                        {
                            "coordinates": option.route,
                            "tooltip": _build_route_tooltip(option),
                        }
                        for option in route_result.routes
                        if option.index != active_route.index
                    ]
                    closure_warning = _build_closure_warning(
                        active_route,
                        route_result.routes,
                    )
                else:
                    raw_markers = list(route_result.markers)
                    route_coordinates = route_result.route
                    active_roads = route_result.roads

                active_markers = _filter_markers(
                    raw_markers,
                    selected_roads,
                    selected_services,
                    filters_enabled,
                )

                route_prefix = (
                    f"{active_route.label}: "
                    if active_route is not None and len(route_result.routes) > 1
                    else ""
                )
                if active_roads:
                    match_label = (
                        "gemäß Filter gefunden."
                        if filters_enabled or selected_roads
                        else "direkt auf der Route gefunden."
                    )
                    route_status = (
                        f"{route_prefix}Autobahnen: {', '.join(active_roads)}. "
                        f"{len(active_markers)} Meldungen {match_label}"
                    )
                    if route_result.failed_requests:
                        route_status += (
                            f" {route_result.failed_requests} Meldungsabfragen "
                            "sind fehlgeschlagen."
                        )
                else:
                    route_status = (
                        f"{route_prefix}Die Route wurde berechnet, aber es wurden keine "
                        "Autobahnnummern erkannt."
                    )
            except RouteSearchError as error:
                search_error = str(error)
                flask_app.logger.warning("Routensuche fehlgeschlagen: %s", error)

        center = (
            route_coordinates[len(route_coordinates) // 2]
            if route_coordinates
            else None
        )
        map_html = create_map(
            active_markers,
            center=center or (49.5, 10.0),
            zoom_start=7 if route_coordinates else 8,
            route=route_coordinates,
            route_tooltip=route_tooltip,
            alternative_routes=alternative_routes,
        )
        return render_template(
            "index.html",
            map_html=map_html,
            origin=origin,
            destination=destination,
            search_error=search_error,
            route_result=route_result,
            route_status=route_status,
            event_services=EVENT_SERVICES,
            selected_motorways=selected_motorways,
            selected_services=selected_services,
            markers=active_markers,
            active_route=active_route,
            active_markers=active_markers,
            closure_warning=closure_warning,
            alternative_count=len(route_result.routes) if route_result else 0,
        )

    return flask_app


app = create_app()


if __name__ == "__main__":
    app.run(host=APP_HOST, port=APP_PORT)

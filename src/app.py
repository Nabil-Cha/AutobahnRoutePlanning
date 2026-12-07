"""Flask application entry point for the Autobahn-Map web UI."""

from flask import Flask, render_template, request

from src.collector import EVENT_SERVICES
from src.config import APP_HOST, APP_PORT
from src.map_view import create_map
from src.route_search import RouteSearchError, RouteSearchResult, search_route


def create_app() -> Flask:
    """Create and configure the Flask application."""
    flask_app = Flask(__name__, template_folder="views")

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
        )

    @flask_app.route("/search", methods=["POST"])
    def search():
        origin = request.form.get("origin", "").strip()
        destination = request.form.get("destination", "").strip()
        search_error = None
        route_result: RouteSearchResult | None = None
        route_status = None
        selected_motorways = request.form.get("motorways", "").strip()
        selected_roads = {
            road.strip().upper().replace(" ", "")
            for road in selected_motorways.split(",")
            if road.strip()
        }
        selected_services = (
            set(request.form.getlist("services"))
            if request.form.get("filters_enabled") == "true"
            else set(EVENT_SERVICES)
        )
        selected_services &= set(EVENT_SERVICES)
        markers = []
        route_coordinates = None

        if not origin or not destination:
            search_error = "Bitte Start und Ziel eingeben."
        else:
            try:
                route_result = search_route(origin, destination)
                route_coordinates = route_result.route
                markers = [
                    marker
                    for marker in route_result.markers
                    if (
                        not selected_roads
                        or str(marker.get("road_id", "")).upper() in selected_roads
                    )
                    and str(marker.get("service", "")) in selected_services
                ]
                if route_result.roads:
                    route_status = (
                        f"Autobahnen: {', '.join(route_result.roads)}. "
                        f"{len(markers)} Meldungen gemäß Filter gefunden."
                    )
                    if route_result.failed_requests:
                        route_status += (
                            f" {route_result.failed_requests} Meldungsabfragen "
                            "sind fehlgeschlagen."
                        )
                else:
                    route_status = (
                        "Die Route wurde berechnet, aber es wurden keine "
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
            markers,
            center=center or (49.5, 10.0),
            zoom_start=7 if route_coordinates else 8,
            route=route_coordinates,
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
            markers=markers,
        )

    return flask_app


app = create_app()


if __name__ == "__main__":
    app.run(host=APP_HOST, port=APP_PORT)

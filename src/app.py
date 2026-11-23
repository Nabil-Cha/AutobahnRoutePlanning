"""Flask application entry point for the Autobahn-Map web UI."""

from flask import Flask, render_template, request

from src.config import APP_HOST, APP_PORT
from src.map_view import create_map
from src.route_search import RouteSearchError, RouteSearchResult, search_route


def create_app() -> Flask:
    """Create and configure the Flask application."""
    flask_app = Flask(__name__)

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
        )

    @flask_app.route("/search", methods=["POST"])
    def search():
        origin = request.form.get("origin", "").strip()
        destination = request.form.get("destination", "").strip()
        search_error = None
        route_result: RouteSearchResult | None = None
        route_status = None
        map_markers = []
        route_coordinates = None

        if not origin or not destination:
            search_error = "Bitte Start und Ziel eingeben."
        else:
            try:
                route_result = search_route(origin, destination)
                map_markers = route_result.markers
                route_coordinates = route_result.route
                if route_result.roads:
                    route_status = (
                        f"Autobahnen: {', '.join(route_result.roads)}. "
                        f"{len(route_result.markers)} Meldungen direkt auf "
                        "der Route gefunden."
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
            map_markers,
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
        )

    return flask_app


app = create_app()


if __name__ == "__main__":
    app.run(host=APP_HOST, port=APP_PORT)

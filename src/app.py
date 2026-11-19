"""Flask application entry point for the Autobahn-Map web UI."""

from flask import Flask, render_template_string

from src.config import APP_HOST, APP_PORT
from src.map_view import create_map
from src.storage import get_markers, init_db


def create_app() -> Flask:
    """Create and configure the Flask application."""
    flask_app = Flask(__name__)
    init_db()

    @flask_app.route("/")
    def autobahn():
        markers = get_markers()
        map_html = create_map(markers)

        return render_template_string(
            '<iframe srcdoc="{{ map_html|escape }}" '
            'style="width:100%;height:100vh;border:0"></iframe>',
            map_html=map_html,
        )

    return flask_app


app = create_app()


if __name__ == "__main__":
    app.run(host=APP_HOST, port=APP_PORT)

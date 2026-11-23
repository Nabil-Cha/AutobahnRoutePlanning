import json
from html import escape
from pathlib import Path

import folium
from flask import Flask, render_template_string
from storage import init_db, get_markers, get_warnings

app = Flask(__name__)
init_db()

WARNING_FILE = Path(__file__).resolve().parent.parent / "warning.json"


def load_warnings():
    with WARNING_FILE.open("r", encoding="utf-8") as file:
        warnings = json.load(file)

    if not isinstance(warnings, list):
        raise ValueError("warning.json muss eine Liste enthalten.")

    return warnings


def create_map():
    markers = get_markers()
    warnings = load_warnings()

    motorway_map = folium.Map(
        location=[51.0, 10.0],
        tiles="OpenStreetMap",
        zoom_start=6,
    )

    marker_layer = folium.FeatureGroup(name="Datenbank-Marker")
    warning_layer = folium.FeatureGroup(name="Verkehrswarnungen")
    locations = []

    for marker in markers:
        location = [marker["lat"], marker["lon"]]
        locations.append(location)

        folium.Marker(
            location=location,
            popup=folium.Popup(
                escape(marker["popup"]),
                max_width=350,
            ),
            tooltip=escape(marker["tooltip"]),
            icon=folium.Icon(color=marker["color"]),
        ).add_to(marker_layer)

    for warning in warnings:
        location = [warning["lat"], warning["lon"]]
        locations.append(location)

        title = escape(warning.get("title") or "Verkehrswarnung")
        subtitle = escape(warning.get("subtitle") or "")

        description = "<br>".join(
            escape(line)
            for line in warning.get("description", [])
        )

        popup = (
            f"<b>{title}</b><br>"
            f"{subtitle}<hr>"
            f"{description}"
        )

        folium.Marker(
            location=location,
            popup=folium.Popup(popup, max_width=450),
            tooltip=title,
            icon=folium.Icon(
                color="orange",
                icon="exclamation-sign",
                prefix="glyphicon",
            ),
        ).add_to(warning_layer)

    marker_layer.add_to(motorway_map)
    warning_layer.add_to(motorway_map)
    folium.LayerControl(collapsed=False).add_to(motorway_map)

    if locations:
        motorway_map.fit_bounds(locations, max_zoom=12)

    return motorway_map.get_root().render()


@app.route("/")
def autobahn():
    try:
        map_html = create_map()
    except FileNotFoundError:
        return "warning.json fehlt. Bitte zuerst den Collector ausführen.", 503
    except (ValueError, KeyError, TypeError):
        app.logger.exception("Kartendaten konnten nicht verarbeitet werden.")
        return "Die Kartendaten haben ein ungültiges Format.", 500

    return render_template_string(
        '<iframe srcdoc="{{ map_html|escape }}" '
        'style="width:100%;height:100vh;border:0"></iframe>',
        map_html=map_html,
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
from html import escape

import folium
from flask import Flask, render_template_string, request

from storage import get_events, get_markers

app = Flask(__name__)

COLORS = {"warning": "orange", "closure": "red", "roadwork": "blue"}
LABELS = {"warning": "Warnungen", "closure": "Sperrungen", "roadwork": "Baustellen"}


def create_map(road=None):
    motorway_map = folium.Map(location=[51.0, 10.0], zoom_start=6, tiles="OpenStreetMap")
    locations = []

    # Manuelle Marker nur in der Gesamtansicht anzeigen.
    if not road:
        markers = folium.FeatureGroup(name="Datenbank-Marker")
        for marker in get_markers():
            point = [marker["lat"], marker["lon"]]
            locations.append(point)
            folium.Marker(
                location=point,
                tooltip=escape(marker["tooltip"]),
                popup=folium.Popup(escape(marker["popup"]), max_width=350),
                icon=folium.Icon(color=marker["color"]),
            ).add_to(markers)
        markers.add_to(motorway_map)

    for category, color in COLORS.items():
        layer = folium.FeatureGroup(name=LABELS[category])
        for event in get_events(category=category, road=road):
            point = [event["lat"], event["lon"]]
            locations.append(point)
            title = escape(event["title"] or LABELS[category])
            subtitle = escape(event["subtitle"] or "")
            description = "<br>".join(escape(str(line)) for line in event["description"])
            popup = f"<b>{title}</b><br>{subtitle}<hr>{description}"
            folium.Marker(
                location=point,
                popup=folium.Popup(popup, max_width=450),
                tooltip=title,
                icon=folium.Icon(color=color, icon="info-sign"),
            ).add_to(layer)
        layer.add_to(motorway_map)

    folium.LayerControl(collapsed=False).add_to(motorway_map)
    if locations:
        motorway_map.fit_bounds(locations, max_zoom=12)
    return motorway_map.get_root().render()


@app.route("/")
def index():
    road = request.args.get("road", "").strip().upper()
    if road and (not road.startswith("A") or not road[1:].isdigit() or len(road) > 4):
        return "Bitte eine gültige Autobahn eingeben, z. B. A3.", 400

    map_html = create_map(road=road or None)
    return render_template_string("""
        <!doctype html><html lang="de"><head><meta charset="utf-8">
        <title>Autobahn-Verkehrslage</title></head>
        <body style="margin:0;font-family:Arial,sans-serif;">
        <form method="get" style="padding:12px;background:#f4f6f9;">
            <label for="road">Autobahn filtern:</label>
            <input id="road" name="road" value="{{ road }}" placeholder="z. B. A3">
            <button type="submit">Anzeigen</button>
            <a href="/" style="margin-left:12px;">Alle anzeigen</a>
        </form>
        <iframe srcdoc="{{ map_html|escape }}" style="width:100%;height:calc(100vh - 60px);border:0;"></iframe>
        </body></html>
    """, road=road, map_html=map_html)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)

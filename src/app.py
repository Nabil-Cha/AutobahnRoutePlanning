from pathlib import Path
import json
import folium
from flask import Flask, render_template_string


app = Flask(__name__)
MARKERS_FILE = Path(__file__).resolve().parent.parent / "markers.json"


def create_map():
    with MARKERS_FILE.open("r", encoding="utf-8") as file:
        markers = json.load(file)

    map = folium.Map(
        location=[49.5, 10.0],
        tiles="OpenStreetMap",
        zoom_start=8
        ) 

    for marker in markers:
        folium.Marker(
            location=[marker.get("lat", 51.7), marker.get("lon", 0)],
            popup=marker.get("popup", "No popup text provided"),
            tooltip=marker.get("tooltip", "No tooltip text provided"),
            icon=folium.Icon(color=marker.get("color", "red"))
        ).add_to(map)

    return map.get_root().render()    


@app.route("/")
def Autobahn():
    map_html = create_map()
    return render_template_string(
        '<iframe srcdoc="{{ map_html|escape }}"'
        'style="width:100%;height:100vh;border=0"></iframe>',
        map_html=map_html
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
import folium
from flask import Flask, render_template_string
from storage import init_db, get_markers


app = Flask(__name__)
init_db()


def create_map():
    markers = get_markers()

    motorway_map = folium.Map(
        location=[49.5, 10.0],
        tiles="OpenStreetMap",
        zoom_start=8
    )

    for marker in markers:
        folium.Marker(
            location=[marker["lat"], marker["lon"]],
            popup=marker["popup"],
            tooltip=marker["tooltip"],
            icon=folium.Icon(color=marker["color"])
        ).add_to(motorway_map)

    return motorway_map.get_root().render()


@app.route("/")
def autobahn():
    map_html = create_map()

    return render_template_string(
        '<iframe srcdoc="{{ map_html|escape }}" '
        'style="width:100%;height:100vh;border:0"></iframe>',
        map_html=map_html
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
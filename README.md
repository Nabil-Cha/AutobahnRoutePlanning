# Autobahn-Map (`ws2627_apip_p1_team02`)

### Ziel

- Nach Eingabe von Start und Ziel werden Route und passende Meldungen über die Autobahn-API abgerufen.
- Route und Meldungen werden auf einer interaktiven OpenStreetMap-Karte (Folium) im Browser dargestellt (Flask + Docker).

---

## Datenquelle: Autobahn-API

- **Basis-URL:** `https://verkehr.autobahn.de/o/autobahn`
- **Betreiber:** Die Autobahn GmbH des Bundes (gelistet auf [bund.dev](https://bund.dev), Dokumentation: <https://autobahn.api.bund.dev>)

---

## Tech-Stack & Abhängigkeiten

| Zweck | Bibliothek / Tool |
|---|---|
| HTTP-Abruf der API | `requests` |
| Karte auf OpenStreetMap-Basis (Leaflet) | `folium` |
| Webserver / Oberfläche | `Flask` |
| Datenspeicherung | `sqlite3` (Python-Standardbibliothek) |
| Containerisierung | Docker / Docker Compose |
| Tests | `pytest` / `unittest` |

---

## Projektstruktur

```text
ws2627_apip_p1_team02/
├── README.md
├── requirements.txt
├── requirements-dev.txt
├── Dockerfile
├── docker-compose.yml
├── markers.json          # Beispiel-/Seed-Daten für Marker
├── .gitignore
├── src/
│   ├── __init__.py
│   ├── app.py            # Flask-App (Einstiegspunkt der Oberfläche)
│   ├── config.py         # Basis-URL, Intervalle, Timeouts, Pfade
│   ├── api_client.py     # Abruf der Autobahn-API
│   ├── models.py         # Datenmodell, Bereinigung
│   ├── storage.py        # SQLite: Speichern und Abfragen
│   ├── collector.py      # Sammler (regelmäßige Snapshots)
│   ├── map_view.py       # Karte (Folium / OpenStreetMap)
│   └── stats.py          # Statistik und Verlauf
├── tests/                # Unit-Tests
├── data/                 # SQLite-Datenbank, Exporte (nicht ins Repo)
└── docs/                 # Dokumentation, API-Beispiele, Diagramme
```

---

## Lokal starten & testen

Beim Start der Flask-App wird eine leere Karte angezeigt. Baustellen, Warnungen
und Sperrungen werden erst nach Eingabe einer Strecke für die erkannten
Autobahnen von der Autobahn-API abgerufen.

### Mit Docker Compose

```bash
docker compose up --build
```

Die Karte ist anschließend unter <http://localhost:8080> erreichbar.
Auf der Seite können Start und Ziel eingegeben werden. Die Routensuche nutzt
Nominatim/OpenStreetMap zur Ortsauflösung und den öffentlichen OSRM-Dienst für
die Fahrroute (inklusive bis zu 3 Alternativrouten); aktuelle Meldungen werden
über die Autobahn-API geladen und bei maximal 50 m Abweichung zur Routenlinie
angezeigt. Eine Zusammenfassung zeigt Distanz, geschätzte Fahrzeit sowie die
Anzahl an Sperrungen, Warnungen und Baustellen und empfiehlt die Route mit den
wenigsten Störungen. Die kleine Toleranz gleicht Koordinatenunterschiede zwischen
den APIs aus. Diese öffentlichen Routingdienste eignen sich für einen Prototyp,
nicht für einen stark genutzten Produktivbetrieb.

### Lokal mit Python

```bash
pip install -r requirements-dev.txt
python -m src.storage    # Optional: Datenbank mit markers.json befüllen
python -m src.app        # Flask-Server starten (Port 8080)
```

### Tests ausführen

```bash
python -m unittest discover -s tests
# oder mit pytest:
pytest
```

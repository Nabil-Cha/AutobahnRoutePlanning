# Autobahn-Map (`ws2627_apip_p1_team02`)

### Ziel

- Daten aller Autobahnen werden über die Autobahn-API abgerufen und bereinigt.
- Daten werden in SQLite gespeichert und auf einer interaktiven OpenStreetMap-Karte (Folium) im Browser dargestellt (Flask + Docker).
- Marker und Popups zeigen Details zu Baustellen, Warnungen und weiteren Ereignissen.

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

### Mit Docker Compose

```bash
docker compose up --build
```

Die Karte ist anschließend unter <http://localhost:8080> erreichbar.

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

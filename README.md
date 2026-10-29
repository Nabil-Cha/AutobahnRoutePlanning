### Ziel

- Daten aller Autobahnen werden abgerufen und bereinigt.
- Alle Daten werden auf einer Karte im Browser dargestellt (Docker)
- Anzeige auf OpenStreetMap mit Markern und Popup mit Details

---

## 2. Datenquelle: Autobahn-API

- **Basis-URL:** `https://verkehr.autobahn.de/o/autobahn`
- **Betreiber:** Die Autobahn GmbH des Bundes (gelistet auf [bund.dev](https://bund.dev), Dokumentation: <https://autobahn.api.bund.dev>)

---

## 3. requirements

### Python-Bibliotheken

| Zweck | Bibliothek |
|---|---|
| HTTP-Abruf der API | `requests` |
| Karte auf OpenStreetMap-Basis (Leaflet) | `folium` |
| Weboberfläche | `streamlit` |
| Karte in Streamlit einbinden | `streamlit-folium` |

---

### Daten und Quellen

- Autobahn-API (Die Autobahn GmbH des Bundes)
- OpenStreetMap als Kartenhintergrund

---

## 4. Projektstruktur (geplant)

```text
projekt/
├── README.md
├── requirements.txt
├── .gitignore
├── src/
│   ├── app.py            # Streamlit-App (Einstiegspunkt der Oberfläche)
│   ├── config.py         # Basis-URL, Intervalle, Timeouts, Pfade
│   ├── api_client.py     # Abruf der Autobahn-API
│   ├── models.py         # Datenmodell, Bereinigung
│   ├── storage.py        # SQLite: Speichern und Abfragen
│   ├── collector.py      # Sammler (regelmäßige Snapshots)
│   ├── map_view.py       # Karte (folium)
│   └── stats.py          # Statistik und Verlauf
├── tests/                # Unit-Tests (pytest)
├── data/                 # SQLite-Datenbank, Exporte (nicht ins Repo)
└── docs/                 # Dokumentation, API-Beispiele, Diagramme
```


---


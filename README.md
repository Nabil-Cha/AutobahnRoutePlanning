# Projekttitel: Webcam-basierte Produktivitätserkennung am Arbeitsplatz

> Arbeitstitel, bitte anpassen (z. B. "FocusCam", "WorkSense" oder "ProductivityWatch").

**Team:** Name 1, Name 2, Name 3
**Lehrveranstaltung:** *(Name der Veranstaltung eintragen)*
**Betreuer:in:** *(Name eintragen)*
**Stand:** *(Datum eintragen)*

---

## 1. Zielsetzung, Projektidee und Lösungsansatz

### Projektidee
Während der Arbeit läuft die Webcam des Mitarbeiters. Aus dem Videobild wird automatisch erkannt, ob die Person konzentriert arbeitet, abgelenkt ist oder nicht am Platz sitzt. Daraus wird in Echtzeit ein Produktivitätsstatus abgeleitet und visualisiert.

### Ziel
- Ein Prototyp, der aus dem Webcam-Livebild den Arbeitszustand einer Person klassifiziert.
- Verständliche Darstellung des Status (Ampelsystem) und eine einfache Auswertung über die Zeit.

### Lösungsansatz
1. **Bildaufnahme:** Webcam-Stream mit OpenCV einlesen.
2. **Erkennung:**
   - Anwesenheit (Person am Platz oder nicht) über Gesichts-/Körpererkennung
   - Blickrichtung / Kopfhaltung (schaut die Person auf den Bildschirm?)
   - Handy-Erkennung über ein Objekterkennungsmodell
3. **Bewertung:** Regelbasierte Logik, die aus den Erkennungen einen Status ableitet (siehe Tabelle).
4. **Ausgabe:** Live-Anzeige mit Statusfarbe und Protokollierung der Zustände mit Zeitstempel.

### Statuslogik (Vorschlag, bitte anpassen)

| Beobachtung | Status | Farbe |
|---|---|---|
| Person am Platz, Blick auf den Bildschirm | Produktiv | Grün |
| Blick dauerhaft abgewandt, Kopf weggedreht | Abgelenkt | Gelb |
| Handy in der Hand / vor dem Gesicht erkannt | Schlecht bewertet (Handynutzung) | Rot |
| Person nicht im Bild / vom Stuhl aufgestanden | Inaktiv | Grau |

> Offene Frage im Team: Soll "Inaktiv" gelb oder grau sein? Schwellwerte (z. B. "nach 10 Sekunden ohne Person = inaktiv") müssen noch festgelegt werden.

---

## 2. Erwartete Ergebnisse (Features)

### Muss-Features
- [ ] Webcam-Livebild einlesen und anzeigen
- [ ] Anwesenheitserkennung (am Platz / nicht am Platz)
- [ ] Handy-Erkennung
- [ ] Ableitung des Status (grün / gelb / rot / grau)
- [ ] Farbige Statusanzeige im Livebild

### Kann-Features
- [ ] Erkennung von Blickrichtung / Kopfhaltung
- [ ] Zeitliche Auswertung (z. B. Anteil produktiver Zeit pro Sitzung)
- [ ] Speicherung der Ergebnisse als CSV/JSON
- [ ] Einfaches Dashboard mit Diagrammen
- [ ] Einstellbare Schwellwerte (Dauer bis "abgelenkt" bzw. "inaktiv")

### Nicht Teil des Projekts
- Dauerhafte Speicherung von Videobildern
- Einsatz im echten Unternehmen / Personalbewertung
- *(weitere Abgrenzungen ergänzen)*

---

## 3. Meilensteine (nach Funktionsbereichen)

### Bereich A: Bildaufnahme und Grundgerüst
- [ ] **M1:** Projektstruktur, Git-Repository, Umgebung (`requirements.txt`) einrichten
- [ ] **M2:** Webcam-Stream mit OpenCV anzeigen

### Bereich B: Erkennung
- [ ] **M3:** Anwesenheitserkennung (Gesicht/Person im Bild)
- [ ] **M4:** Handy-Erkennung mit vortrainiertem Modell
- [ ] **M5:** Kopfhaltung / Blickrichtung (optional)

### Bereich C: Bewertungslogik
- [ ] **M6:** Statusregeln und Schwellwerte umsetzen
- [ ] **M7:** Glättung gegen Fehlalarme (z. B. Status muss mehrere Sekunden stabil sein)

### Bereich D: Ausgabe und Auswertung
- [ ] **M8:** Farbige Statusanzeige im Livebild
- [ ] **M9:** Protokollierung (CSV/JSON) und einfache Auswertung
- [ ] **M10:** Dashboard / Diagramme (optional)

### Bereich E: Test und Abschluss
- [ ] **M11:** Tests mit verschiedenen Personen, Lichtverhältnissen, Kameraabständen
- [ ] **M12:** Dokumentation, Abschlusspräsentation

| Meilenstein | Zieltermin | Verantwortlich |
|---|---|---|
| M1 – M2 | *TT.MM.JJJJ* | *Name* |
| M3 – M5 | *TT.MM.JJJJ* | *Name* |
| M6 – M7 | *TT.MM.JJJJ* | *Name* |
| M8 – M10 | *TT.MM.JJJJ* | *Name* |
| M11 – M12 | *TT.MM.JJJJ* | *Name* |

---

## 4. Benötigte Ressourcen

### Python-Bibliotheken
| Zweck | Bibliothek |
|---|---|
| Webcam und Bildverarbeitung | `opencv-python` |
| Gesicht, Pose, Blickrichtung | `mediapipe` |
| Objekterkennung (Handy) | `ultralytics` (YOLO) oder `torch` + `torchvision` |
| Datenverarbeitung | `numpy`, `pandas` |
| Diagramme / Dashboard | `matplotlib`, optional `streamlit` |
| Oberfläche (optional) | `tkinter` oder `streamlit` |

### Hardware und Umgebung
- Rechner mit Webcam (idealerweise mit GPU, sonst läuft alles auf der CPU, dann langsamer)
- Python 3.10 oder neuer, virtuelle Umgebung (`venv`)
- GitLab-Repository für Code, Issues und Dokumentation

### Daten
- Vortrainierte Modelle (z. B. YOLO mit COCO-Datensatz, der die Klasse "cell phone" enthält)
- Eigene Testaufnahmen (mit Einverständnis der Beteiligten) zur Überprüfung

---

## 5. Mögliche Herausforderungen und Risiken

| Risiko | Auswirkung | Gegenmaßnahme |
|---|---|---|
| **Datenschutz (DSGVO):** Webcam-Überwachung von Beschäftigten ist rechtlich und ethisch heikel | Das Konzept wäre im echten Einsatz kaum zulässig | Nur Prototyp mit freiwilligen Testpersonen, schriftliches Einverständnis, Verarbeitung nur lokal, keine Speicherung von Videobildern |
| Fehlerkennungen bei Handy (z. B. Stift, Fernbedienung) | Falsche Bewertung | Schwellwerte, Glättung über mehrere Frames, Modell testen/ggf. nachtrainieren |
| Schlechte Lichtverhältnisse, Brille, Maske, unterschiedliche Kamerawinkel | Gesicht wird nicht erkannt | Tests unter verschiedenen Bedingungen, Hinweise zur Kameraposition |
| Geringe Performance (Echtzeit) | Ruckeliges Bild | Kleinere Modelle, geringere Auflösung, nur jedes n-te Bild analysieren |
| "Abgelenkt" ist schwer eindeutig zu definieren (Notizen schreiben, nachdenken) | Unfaire Bewertung | Klare Regeln im Team festlegen, Grenzen der Methode in der Doku benennen |
| Zeitplan / Teamarbeit | Verzögerungen | Meilensteine als GitLab-Issues, regelmäßige Abstimmung |

---

## 6. Projektstruktur (geplant)

```
projekt/
├── README.md
├── requirements.txt
├── src/
│   ├── main.py            # Einstiegspunkt
│   ├── camera.py          # Webcam-Zugriff
│   ├── detection.py       # Anwesenheit, Handy, Blickrichtung
│   ├── status.py          # Bewertungslogik
│   └── logger.py          # Protokollierung
├── data/                  # Testdaten, Logs (nicht ins Repo, falls personenbezogen)
└── docs/                  # Dokumentation, Diagramme
```

## 7. Installation und Start *(wird später ergänzt)*

```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python src/main.py
```
# Projekttitel: Webcam-basierte ProduktivitÃ¤tserkennung am Arbeitsplatz

> Arbeitstitel, bitte anpassen (z. B. "FocusCam", "WorkSense" oder "ProductivityWatch").

**Team:** Name 1, Name 2, Name 3
**Lehrveranstaltung:** *(Name der Veranstaltung eintragen)*
**Betreuer:in:** *(Name eintragen)*
**Stand:** *(Datum eintragen)*

---

## 1. Zielsetzung, Projektidee und LÃ¶sungsansatz

### Projektidee
WÃ¤hrend der Arbeit lÃ¤uft die Webcam des Mitarbeiters. Aus dem Videobild wird automatisch erkannt, ob die Person konzentriert arbeitet, abgelenkt ist oder nicht am Platz sitzt. Daraus wird in Echtzeit ein ProduktivitÃ¤tsstatus abgeleitet und visualisiert.

### Ziel
- Ein Prototyp, der aus dem Webcam-Livebild den Arbeitszustand einer Person klassifiziert.
- VerstÃ¤ndliche Darstellung des Status (Ampelsystem) und eine einfache Auswertung Ã¼ber die Zeit.

### LÃ¶sungsansatz
1. **Bildaufnahme:** Webcam-Stream mit OpenCV einlesen.
2. **Erkennung:**
   - Anwesenheit (Person am Platz oder nicht) Ã¼ber Gesichts-/KÃ¶rpererkennung
   - Blickrichtung / Kopfhaltung (schaut die Person auf den Bildschirm?)
   - Handy-Erkennung Ã¼ber ein Objekterkennungsmodell
3. **Bewertung:** Regelbasierte Logik, die aus den Erkennungen einen Status ableitet (siehe Tabelle).
4. **Ausgabe:** Live-Anzeige mit Statusfarbe und Protokollierung der ZustÃ¤nde mit Zeitstempel.

### Statuslogik (Vorschlag, bitte anpassen)

| Beobachtung | Status | Farbe |
|---|---|---|
| Person am Platz, Blick auf den Bildschirm | Produktiv | GrÃ¼n |
| Blick dauerhaft abgewandt, Kopf weggedreht | Abgelenkt | Gelb |
| Handy in der Hand / vor dem Gesicht erkannt | Schlecht bewertet (Handynutzung) | Rot |
| Person nicht im Bild / vom Stuhl aufgestanden | Inaktiv | Grau |

> Offene Frage im Team: Soll "Inaktiv" gelb oder grau sein? Schwellwerte (z. B. "nach 10 Sekunden ohne Person = inaktiv") mÃ¼ssen noch festgelegt werden.

---

## 2. Erwartete Ergebnisse (Features)

### Muss-Features
- [ ] Webcam-Livebild einlesen und anzeigen
- [ ] Anwesenheitserkennung (am Platz / nicht am Platz)
- [ ] Handy-Erkennung
- [ ] Ableitung des Status (grÃ¼n / gelb / rot / grau)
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
- *(weitere Abgrenzungen ergÃ¤nzen)*

---

## 3. Meilensteine (nach Funktionsbereichen)

### Bereich A: Bildaufnahme und GrundgerÃ¼st
- [ ] **M1:** Projektstruktur, Git-Repository, Umgebung (`requirements.txt`) einrichten
- [ ] **M2:** Webcam-Stream mit OpenCV anzeigen

### Bereich B: Erkennung
- [ ] **M3:** Anwesenheitserkennung (Gesicht/Person im Bild)
- [ ] **M4:** Handy-Erkennung mit vortrainiertem Modell
- [ ] **M5:** Kopfhaltung / Blickrichtung (optional)

### Bereich C: Bewertungslogik
- [ ] **M6:** Statusregeln und Schwellwerte umsetzen
- [ ] **M7:** GlÃ¤ttung gegen Fehlalarme (z. B. Status muss mehrere Sekunden stabil sein)

### Bereich D: Ausgabe und Auswertung
- [ ] **M8:** Farbige Statusanzeige im Livebild
- [ ] **M9:** Protokollierung (CSV/JSON) und einfache Auswertung
- [ ] **M10:** Dashboard / Diagramme (optional)

### Bereich E: Test und Abschluss
- [ ] **M11:** Tests mit verschiedenen Personen, LichtverhÃ¤ltnissen, KameraabstÃ¤nden
- [ ] **M12:** Dokumentation, AbschlussprÃ¤sentation

| Meilenstein | Zieltermin | Verantwortlich |
|---|---|---|
| M1 â€“ M2 | *TT.MM.JJJJ* | *Name* |
| M3 â€“ M5 | *TT.MM.JJJJ* | *Name* |
| M6 â€“ M7 | *TT.MM.JJJJ* | *Name* |
| M8 â€“ M10 | *TT.MM.JJJJ* | *Name* |
| M11 â€“ M12 | *TT.MM.JJJJ* | *Name* |

---

## 4. BenÃ¶tigte Ressourcen

### Python-Bibliotheken
| Zweck | Bibliothek |
|---|---|
| Webcam und Bildverarbeitung | `opencv-python` |
| Gesicht, Pose, Blickrichtung | `mediapipe` |
| Objekterkennung (Handy) | `ultralytics` (YOLO) oder `torch` + `torchvision` |
| Datenverarbeitung | `numpy`, `pandas` |
| Diagramme / Dashboard | `matplotlib`, optional `streamlit` |
| OberflÃ¤che (optional) | `tkinter` oder `streamlit` |

### Hardware und Umgebung
- Rechner mit Webcam (idealerweise mit GPU, sonst lÃ¤uft alles auf der CPU, dann langsamer)
- Python 3.10 oder neuer, virtuelle Umgebung (`venv`)
- GitLab-Repository fÃ¼r Code, Issues und Dokumentation

### Daten
- Vortrainierte Modelle (z. B. YOLO mit COCO-Datensatz, der die Klasse "cell phone" enthÃ¤lt)
- Eigene Testaufnahmen (mit EinverstÃ¤ndnis der Beteiligten) zur ÃœberprÃ¼fung

---

## 5. MÃ¶gliche Herausforderungen und Risiken

| Risiko | Auswirkung | GegenmaÃŸnahme |
|---|---|---|
| **Datenschutz (DSGVO):** Webcam-Ãœberwachung von BeschÃ¤ftigten ist rechtlich und ethisch heikel | Das Konzept wÃ¤re im echten Einsatz kaum zulÃ¤ssig | Nur Prototyp mit freiwilligen Testpersonen, schriftliches EinverstÃ¤ndnis, Verarbeitung nur lokal, keine Speicherung von Videobildern |
| Fehlerkennungen bei Handy (z. B. Stift, Fernbedienung) | Falsche Bewertung | Schwellwerte, GlÃ¤ttung Ã¼ber mehrere Frames, Modell testen/ggf. nachtrainieren |
| Schlechte LichtverhÃ¤ltnisse, Brille, Maske, unterschiedliche Kamerawinkel | Gesicht wird nicht erkannt | Tests unter verschiedenen Bedingungen, Hinweise zur Kameraposition |
| Geringe Performance (Echtzeit) | Ruckeliges Bild | Kleinere Modelle, geringere AuflÃ¶sung, nur jedes n-te Bild analysieren |
| "Abgelenkt" ist schwer eindeutig zu definieren (Notizen schreiben, nachdenken) | Unfaire Bewertung | Klare Regeln im Team festlegen, Grenzen der Methode in der Doku benennen |
| Zeitplan / Teamarbeit | VerzÃ¶gerungen | Meilensteine als GitLab-Issues, regelmÃ¤ÃŸige Abstimmung |

---

## 6. Projektstruktur (geplant)

```
projekt/
â”œâ”€â”€ README.md
â”œâ”€â”€ requirements.txt
â”œâ”€â”€ src/
â”‚   â”œâ”€â”€ main.py            # Einstiegspunkt
â”‚   â”œâ”€â”€ camera.py          # Webcam-Zugriff
â”‚   â”œâ”€â”€ detection.py       # Anwesenheit, Handy, Blickrichtung
â”‚   â”œâ”€â”€ status.py          # Bewertungslogik
â”‚   â””â”€â”€ logger.py          # Protokollierung
â”œâ”€â”€ data/                  # Testdaten, Logs (nicht ins Repo, falls personenbezogen)
â””â”€â”€ docs/                  # Dokumentation, Diagramme
```

## 7. Installation und Start *(wird spÃ¤ter ergÃ¤nzt)*

```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python src/main.py
```

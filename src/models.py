import math


def clean_text(value):
    if value is None:
        return ""
    return " ".join(str(value).split())


def clean_events(events, category):
    """Bringt Warnungen, Sperrungen und Baustellen in dasselbe Datenformat."""
    cleaned = []
    seen = set()
    skipped = 0

    for event in events:
        if not isinstance(event, dict):
            skipped += 1
            continue

        coordinate = event.get("coordinate")
        if not isinstance(coordinate, dict):
            skipped += 1
            continue

        try:
            lat = float(coordinate["lat"])
            lon = float(coordinate["long"])
        except (KeyError, ValueError, TypeError):
            skipped += 1
            continue

        if not (math.isfinite(lat) and -90 <= lat <= 90 and
                math.isfinite(lon) and -180 <= lon <= 180):
            skipped += 1
            continue

        identifier = clean_text(event.get("identifier"))
        road = clean_text(event.get("road"))
        if not identifier or not road or (road, identifier) in seen:
            skipped += 1
            continue
        seen.add((road, identifier))

        description = event.get("description") or []
        if not isinstance(description, list):
            description = [description]

        cleaned.append({
            "external_id": identifier,
            "road": road,
            "category": category,
            "title": clean_text(event.get("title")),
            "subtitle": clean_text(event.get("subtitle")),
            "description": [text for line in description if (text := clean_text(line))],
            "lat": lat,
            "lon": lon,
            "start_timestamp": clean_text(event.get("startTimestamp")),
        })

    print(f"{category}: {len(cleaned)} gültig, {skipped} übersprungen.")
    return cleaned


def clean_warnings(warnings):
    return clean_events(warnings, "warning")


def clean_closures(closures):
    return clean_events(closures, "closure")


def clean_roadworks(roadworks):
    return clean_events(roadworks, "roadwork")

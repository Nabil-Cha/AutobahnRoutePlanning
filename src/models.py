import math


def clean_text(value):
    if value is None:
        return ""
    return " ".join(str(value).split())


def clean_warnings(warnings):
    result = []
    seen = set()
    skipped = 0

    for warning in warnings:
        coordinate = warning.get("coordinate")

        if not isinstance(coordinate, dict):
            skipped += 1
            continue

        try:
            lat = float(coordinate["lat"])
            lon = float(coordinate["long"])
        except (KeyError, TypeError, ValueError):
            skipped += 1
            continue

        if not (
            math.isfinite(lat) and -90 <= lat <= 90
            and math.isfinite(lon) and -180 <= lon <= 180
        ):
            skipped += 1
            continue

        identifier = clean_text(warning.get("identifier"))
        road = clean_text(warning.get("road"))

        if not identifier or not road:
            skipped += 1
            continue

        key = (road, identifier)

        if key in seen:
            skipped += 1
            continue

        seen.add(key)

        description = warning.get("description") or []

        if not isinstance(description, list):
            description = [description]

        description = [
            text
            for line in description
            if (text := clean_text(line))
        ]

        result.append({
            "external_id": identifier,
            "road": road,
            "category": "warning",
            "title": clean_text(warning.get("title")),
            "subtitle": clean_text(warning.get("subtitle")),
            "description": description,
            "lat": lat,
            "lon": lon,
            "start_timestamp": clean_text(
                warning.get("startTimestamp")
            ),
        })

    print(f"{len(result)} gültige Warnmeldungen, {skipped} übersprungen.")
    return result
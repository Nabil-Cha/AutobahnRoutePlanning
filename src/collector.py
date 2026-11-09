import json
from pathlib import Path

import requests

from api_client import get_roads
from config import BASE_URL, TIMEOUT_SECONDS
from models import clean_warnings


PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_FILE = PROJECT_ROOT / "warning.json"


def collect_warnings():
    roads = list(dict.fromkeys(get_roads()))

    if not roads:
        raise ValueError("Die API hat keine Autobahnen geliefert.")

    all_warnings = []
    failed_roads = []
    roads_with_warnings = 0

    print(f"{len(roads)} Autobahnen werden abgefragt.\n")

    with requests.Session() as session:
        for position, road in enumerate(roads, start=1):
            try:
                response = session.get(
                    f"{BASE_URL}/{road}/services/warning",
                    timeout=TIMEOUT_SECONDS,
                )
                response.raise_for_status()

                if response.status_code == 204:
                    warnings = []
                else:
                    data = response.json()
                    warnings = (
                        data.get("warning")
                        if isinstance(data, dict)
                        else None
                    )

                if not isinstance(warnings, list):
                    raise ValueError("Keine gültige Warnmeldungsliste.")

                if not all(isinstance(item, dict) for item in warnings):
                    raise ValueError("Ungültiger Eintrag in der Antwort.")

                all_warnings.extend(
                    {**warning, "road": road}
                    for warning in warnings
                )

                if warnings:
                    roads_with_warnings += 1

                print(
                    f"[{position}/{len(roads)}] "
                    f"{road}: {len(warnings)} Warnmeldungen"
                )

            except (requests.RequestException, ValueError) as error:
                failed_roads.append(road)
                print(f"[{position}/{len(roads)}] {road}: FEHLER – {error}")

    print(f"\nAutobahnen mit Warnmeldungen: {roads_with_warnings}")
    print(f"Empfangene Warnmeldungen: {len(all_warnings)}")
    print(f"Fehlgeschlagene Abrufe: {len(failed_roads)}")

    if failed_roads:
        raise ValueError(
            "Abruf unvollständig. Betroffene Autobahnen: "
            + ", ".join(failed_roads)
        )

    return all_warnings


def main():
    try:
        raw_warnings = collect_warnings()
        warnings = clean_warnings(raw_warnings)

        if raw_warnings and not warnings:
            raise ValueError(
                "Alle empfangenen Warnmeldungen wurden aussortiert."
            )

        temporary_file = OUTPUT_FILE.with_suffix(".json.tmp")

        with temporary_file.open("w", encoding="utf-8") as file:
            json.dump(
                warnings,
                file,
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            )

        temporary_file.replace(OUTPUT_FILE)

    except (requests.RequestException, ValueError, OSError) as error:
        print(f"\nSammlung fehlgeschlagen: {error}")
        print("Eine vorhandene warning.json wurde nicht ersetzt.")
        raise SystemExit(1)

    print(f"\n{len(warnings)} Warnmeldungen gespeichert.")
    print(f"Datei: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
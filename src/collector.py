import json
from pathlib import Path

import requests

from api_client import get_warnings
from models import clean_warnings


PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_FILE = PROJECT_ROOT / "warning.json"


def main():
    try:
        raw_warnings = get_warnings()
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
        print(f"Sammlung fehlgeschlagen: {error}")
        print("Eine vorhandene warning.json wurde nicht ersetzt.")
        raise SystemExit(1)

    print(f"Gespeichert: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
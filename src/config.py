"""Central configuration for the Autobahn-Map application."""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = Path(os.getenv("AUTOBAHN_DB_PATH", str(DATA_DIR / "autobahn.db")))
MARKERS_SEED_PATH = PROJECT_ROOT / "markers.json"

AUTOBAHN_API_BASE_URL = os.getenv(
    "AUTOBAHN_API_BASE_URL",
    "https://verkehr.autobahn.de/o/autobahn",
)
API_TIMEOUT_SECONDS = float(os.getenv("API_TIMEOUT_SECONDS", "10.0"))
COLLECTION_INTERVAL_SECONDS = int(os.getenv("COLLECTION_INTERVAL_SECONDS", "300"))

APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT = int(os.getenv("APP_PORT", "8080"))

DEFAULT_MAP_CENTER = (49.5, 10.0)
DEFAULT_MAP_ZOOM = 8

"""HTTP client for the German Autobahn API (https://verkehr.autobahn.de/o/autobahn)."""

import requests
from requests.utils import quote

from src.config import API_TIMEOUT_SECONDS, AUTOBAHN_API_BASE_URL


class AutobahnApiError(Exception):
    """Raised when an Autobahn API request fails or returns invalid data."""


class AutobahnClient:
    """Client wrapper for querying Autobahn endpoints."""

    def __init__(
        self,
        base_url: str = AUTOBAHN_API_BASE_URL,
        timeout: float = API_TIMEOUT_SECONDS,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _get_json(self, path: str) -> dict[str, object] | None:
        url = f"{self.base_url}/{path.lstrip('/')}"

        try:
            response = requests.get(url, timeout=self.timeout)
            if response.status_code == 204:
                return None
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException as error:
            raise AutobahnApiError(
                f"Autobahn-API-Anfrage an {url} fehlgeschlagen: {error}"
            ) from error
        except ValueError as error:
            raise AutobahnApiError(
                f"Autobahn-API lieferte ungültiges JSON von {url}."
            ) from error

        if not isinstance(payload, dict):
            raise AutobahnApiError(
                f"Autobahn-API lieferte ein ungültiges Datenformat von {url}."
            )
        return payload

    def list_roads(self) -> list[str]:
        """Return available Autobahn identifiers (e.g. ['A1', 'A3', ...])."""
        payload = self._get_json("")
        if payload is None:
            raise AutobahnApiError("Autobahn-API lieferte keine Autobahnliste.")
        roads = payload.get("roads")
        if not isinstance(roads, list) or not all(
            isinstance(road, str) for road in roads
        ):
            raise AutobahnApiError(
                "Autobahn-API lieferte keine gültige Liste der Autobahnen."
            )
        return roads

    def list_service(self, road_id: str, service: str) -> list[dict[str, object]]:
        """Return the events of one service for a specific Autobahn."""
        payload = self._get_json(
            f"{quote(road_id, safe='')}/services/{quote(service, safe='')}"
        )
        if payload is None:
            return []
        events = payload.get(service)
        if not isinstance(events, list) or not all(
            isinstance(event, dict) for event in events
        ):
            raise AutobahnApiError(
                f"Autobahn-API lieferte ungültige {service}-Daten für {road_id}."
            )
        return events

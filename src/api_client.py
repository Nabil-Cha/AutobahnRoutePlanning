"""HTTP client for the German Autobahn API (https://verkehr.autobahn.de/o/autobahn)."""

from src.config import API_TIMEOUT_SECONDS, AUTOBAHN_API_BASE_URL


class AutobahnApiError(Exception):
    """Raised when an Autobahn API request fails or returns invalid data."""


class AutobahnClient:
    """Client wrapper for querying Autobahn endpoints (to be implemented)."""

    def __init__(
        self,
        base_url: str = AUTOBAHN_API_BASE_URL,
        timeout: float = API_TIMEOUT_SECONDS,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def list_roads(self) -> list[str]:
        """Return available Autobahn identifiers (e.g. ['A1', 'A3', ...])."""
        raise NotImplementedError("AutobahnClient.list_roads is not implemented yet.")

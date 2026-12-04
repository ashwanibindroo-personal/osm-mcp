"""HTTP client for OpenStreetMap services."""

import asyncio
import time
from typing import Any

import httpx

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "osm-mcp/0.1 (+https://github.com/ashwanibindroo-personal/osm-mcp)"
TIMEOUT_SECONDS = 10.0
MIN_INTERVAL_SECONDS = 1.0 # Nominatim usage policy: at most 1 request per second

class NominatimClient:
    """Calls the Nominatim geocoding API and respects its rate limit."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._last_request = 0.0

    async def _wait_for_slot(self) -> None:
        """Wait until at least one second has passed since the last request."""
        async with self._lock:
            elapsed = time.monotonic() - self._last_request
            if elapsed < MIN_INTERVAL_SECONDS:
                await asyncio.sleep(MIN_INTERVAL_SECONDS - elapsed)
            self._last_request = time.monotonic()

    async def search(self, query: str, limit: int = 3) -> list[dict[str, Any]]:
        """return raw Nominatim matches for a free text query"""
        await self._wait_for_slot()
        params = {"q": query, "format": "jsonv2", "limit":limit}
        headers = {"User-Agent": USER_AGENT}
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.get(NOMINATIM_URL, params=params, headers=headers)
            response.raise_for_status()
            return response.json()
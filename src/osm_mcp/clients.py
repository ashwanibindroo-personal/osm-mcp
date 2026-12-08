"""HTTP clients for OpenStreetMap services."""

import asyncio
import time
from typing import Any

import httpx

USER_AGENT = "osm-mcp/0.1 (+https://github.com/ashwanibindroo-personal/osm-mcp)"

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_TIMEOUT_SECONDS = 10.0
NOMINATIM_MIN_INTERVAL_SECONDS = 1.0 # Nominatim usage policy: at most 1 request per second

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OVERPASS_QUERY_TIMEOUT_SECONDS = 25 # Limit sent to the Overpass server
OVERPASS_HTTP_TIMEOUT_SECONDS = 30.0 # Must be longer than the query limit
OVERPASS_MIN_INTERVAL_SECONDS = 1.0 # Be gentle with the shared public server


class RateLimiter:
    """Allows at most one call per 'min_interval' seconds, across all callers."""
    def __init__(self, min_interval: float) -> None:
        self._min_interval = min_interval
        self._lock = asyncio.Lock()
        self._last_call = 0.0

    async def wait(self) -> None:
        """Wait until enough time has passed since the last call."""
        async with self._lock:
            elapsed = time.monotonic() - self._last_call
            if elapsed < self._min_interval:
                await asyncio.sleep(self._min_interval - elapsed)
            self._last_call = time.monotonic()


class NominatimClient:
    """Calls the Nominatim geocoding API and respects its rate limit."""

    def __init__(self) -> None:
        self._limiter = RateLimiter(NOMINATIM_MIN_INTERVAL_SECONDS)

    async def search(self, query: str, limit: int = 3) -> list[dict[str, Any]]:
        """Return raw Nominatim matches for a free-text query"""
        await self._limiter.wait()
        params = {"q": query, "format": "jsonv2", "limit":limit}
        headers = {"User-Agent": USER_AGENT}
        async with httpx.AsyncClient(timeout=NOMINATIM_TIMEOUT_SECONDS) as client:
            response = await client.get(NOMINATIM_URL, params=params, headers=headers)
            response.raise_for_status()
            return response.json()

class OverpassClient:
    """Runs Overpass API queries and respects a rate limit."""

    def __init__(self) -> None:
        self._limiter = RateLimiter(OVERPASS_MIN_INTERVAL_SECONDS)

    async def find_amenities(
            self,latitude: float, longitude: float, amenity: str, radius_m: int) -> list[dict[str, Any]]:
        """Return raw OSM elements tagged amenity=<amenity> with radius_m meters.
        
        The caller must validate 'amenity', because it is placed inside the query."""

        query = (
            f"[out:json][timeout: {OVERPASS_QUERY_TIMEOUT_SECONDS}];"
            f'nwr["amenity"="{amenity}"](around:{radius_m},{latitude},{longitude});'
            "out center;"
        )
        await self._limiter.wait()
        headers = {"User-Agent": USER_AGENT}
        async with httpx.AsyncClient(timeout=OVERPASS_HTTP_TIMEOUT_SECONDS) as client:
            response = await client.post(OVERPASS_URL, data={"data": query}, headers=headers)
            response.raise_for_status()
            return response.json()["elements"]
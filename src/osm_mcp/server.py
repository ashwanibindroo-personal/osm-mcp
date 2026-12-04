"""MCP server exposing OpenStreetMap tools to AI agents."""

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from osm_mcp.clients import NominatimClient

mcp = MCPServer("osm")
nominatim = NominatimClient()

@mcp.tool()
async def geocode(address: str, limit: int = 3) -> dict:
    """Convert an address or place name into latitude and longitude.
    
    Uses OpenStreetMap Nominatim. Returns up to 'limit' matches, best match first.
    
    Args:
        address: Address or place name, for example "Shaniwar Wada, Pune, India".
        limit: Maximum number of matches to return, from 1 to 5.
    """
    if not address.strip():
        raise ToolError("address must not be empty")
    if not 1<= limit <= 5:
        raise ToolError("limit must be between 1 and 5.")

    try:
        places = await nominatim.search(address, limit=limit)
    except httpx.HTTPError as error:
        raise ToolError(f"Nominatim request failed: {error}") from error

    if not places:
        return {
            "query": address,
            "results": [],
            "hint": "No match found. Add the city and country to the address.",
        }
    results = [
        {
            "name": place.get("display_name"),
            "latitude": float(place["lat"]),
            "longitude": float(place["lon"]),
            "category": place.get("category"),
            "type": place.get("type"),
        }
        for place in places
    ]
    return {"query": address, "results": results}

def main() -> None:
    """Start the MCP server over stdio."""
    mcp.run(transport="stdio")
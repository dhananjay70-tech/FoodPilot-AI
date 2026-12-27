"""Geocoding helpers backed by the public Nominatim API.

No API keys required. All functions fail soft: network/parse problems
raise GeocodeError which routes translate into 502 responses so the
frontend can fall back to manual entry.
"""

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass

NOMINATIM_URL = "https://nominatim.openstreetmap.org"
USER_AGENT = "FoodPilotAI/1.0 (foodpilot location picker)"
TIMEOUT_SECONDS = 8


class GeocodeError(Exception):
    pass


@dataclass
class PlaceSuggestion:
    display_name: str
    lat: float
    lon: float
    city: str | None
    locality: str | None


def _get(path: str, params: dict) -> object:
    query = urllib.parse.urlencode(params)
    req = urllib.request.Request(
        f"{NOMINATIM_URL}{path}?{query}", headers={"User-Agent": USER_AGENT}
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        raise GeocodeError(str(exc)) from exc


def _pick_address(addr: dict, *keys: str) -> str | None:
    for key in keys:
        value = addr.get(key)
        if value:
            return value
    return None


def search_places(query: str, limit: int = 6) -> list[PlaceSuggestion]:
    """Autocomplete for a free-text place query (city/locality/address)."""
    data = _get(
        "/search",
        {"q": query, "format": "jsonv2", "limit": limit, "addressdetails": 1},
    )
    if not isinstance(data, list):
        return []
    out = []
    for item in data:
        addr = item.get("address") or {}
        out.append(
            PlaceSuggestion(
                display_name=item.get("display_name", ""),
                lat=float(item["lat"]),
                lon=float(item["lon"]),
                city=_pick_address(addr, "city", "town", "village", "county"),
                locality=_pick_address(addr, "suburb", "neighbourhood", "quarter", "city_district"),
            )
        )
    return out


def reverse_geocode(lat: float, lon: float) -> dict:
    """Resolve coordinates to city/locality for the location banner."""
    data = _get(
        "/reverse",
        {"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 16, "addressdetails": 1},
    )
    addr = data.get("address") or {}
    city = _pick_address(addr, "city", "town", "village", "county")
    locality = _pick_address(addr, "suburb", "neighbourhood", "quarter", "city_district") or city
    return {
        "lat": lat,
        "lon": lon,
        "city": city,
        "locality": locality,
        "state": addr.get("state"),
        "postal_code": addr.get("postcode"),
        "display_name": data.get("display_name", ""),
    }

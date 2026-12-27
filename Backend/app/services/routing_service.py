"""Road routes from the public OSRM server.

Fails soft: any problem returns None and the caller says no route is available.
The public demo server is for light use; set OSRM_BASE_URL for anything more.
"""

import json
import logging
import time
import urllib.request

from app.core.config import settings

logger = logging.getLogger(__name__)

_cache: dict[tuple, tuple[float, dict | None]] = {}
_OK_SECONDS, _FAILED_SECONDS, _MAX_ENTRIES = 600, 30, 256


def _fetch(points: tuple[tuple[float, float], ...]) -> dict:
    path = ";".join(f"{lng},{lat}" for lat, lng in points)
    url = f"{settings.osrm_base_url}/route/v1/driving/{path}?overview=full&geometries=geojson"
    req = urllib.request.Request(url, headers={"User-Agent": "FoodPilotAI/1.0"})
    with urllib.request.urlopen(req, timeout=settings.osrm_timeout_seconds) as resp:
        return json.loads(resp.read().decode("utf-8"))


def road_route(points: list[tuple[float, float]]) -> dict | None:
    """Route through (lat, lng) points in order, or None if it cannot be had."""
    if len(points) < 2:
        return None
    # about 11 m: a rider who has barely moved reuses the last route
    key = tuple((round(lat, 4), round(lng, 4)) for lat, lng in points)
    now = time.monotonic()
    cached = _cache.get(key)
    if cached and cached[0] > now:
        return cached[1]
    result = None
    try:
        data = _fetch(key)
        if data.get("code") == "Ok":
            best = data["routes"][0]
            result = {
                "distance_km": round(best["distance"] / 1000, 2),
                "duration_minutes": max(1, round(best["duration"] / 60)),
                "geometry": [[lat, lng] for lng, lat in best["geometry"]["coordinates"]],
            }
    except Exception as exc:  # network, timeout, bad payload
        logger.warning("Routing unavailable: %s", type(exc).__name__)
    if len(_cache) >= _MAX_ENTRIES:
        _cache.clear()
    _cache[key] = (now + (_OK_SECONDS if result else _FAILED_SECONDS), result)
    return result

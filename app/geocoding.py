"""Turn a bowling house's street address into map coordinates.

Uses OpenStreetMap's free Nominatim service. Its usage policy allows at
most one request per second and asks clients to identify themselves
with a User-Agent. Everything provider-specific lives in this module, so
switching providers means replacing `geocode`.
"""

import logging
import time
from typing import NamedTuple

import httpx
from decouple import config

from app.db.models import LocationBase

GEOCODER_URL = config(
    "GEOCODER_URL", default="https://nominatim.openstreetmap.org/search"
)
USER_AGENT = "BowlingWorldAPI/0.1"
TIMEOUT_SECONDS = 10
MIN_SECONDS_BETWEEN_REQUESTS = 1.0

log = logging.getLogger(__name__)
_last_request_at = 0.0


class Coordinates(NamedTuple):
    """A point on the map, in decimal degrees."""

    latitude: float
    longitude: float


def geocode(location: LocationBase) -> Coordinates | None:
    """Look up a location's coordinates; None if it can't be found."""
    params = {
        "street": location.address,
        "city": location.city,
        "state": location.state,
        "postalcode": location.zip,
        "countrycodes": "us",
        "format": "jsonv2",
        "limit": 1,
    }
    _wait_for_rate_limit()
    try:
        response = httpx.get(
            GEOCODER_URL,
            params=params,
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        results = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("Geocoding %r failed: %s", location.name, exc)
        return None
    return _first_result(results)


def _first_result(results: object) -> Coordinates | None:
    if not isinstance(results, list) or not results:
        return None
    try:
        return Coordinates(float(results[0]["lat"]), float(results[0]["lon"]))
    except KeyError, TypeError, ValueError:
        return None


def _wait_for_rate_limit() -> None:
    global _last_request_at  # noqa: PLW0603 - one shared limiter
    wait = MIN_SECONDS_BETWEEN_REQUESTS - (time.monotonic() - _last_request_at)
    if wait > 0:
        time.sleep(wait)
    _last_request_at = time.monotonic()

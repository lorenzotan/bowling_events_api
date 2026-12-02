import httpx
import pytest

from app import geocoding
from app.db.models import LocationCreate

LOCATION = LocationCreate(
    name="Cal Bowl",
    address="2500 E Carson St",
    city="Lakewood",
    state="CA",
    zip="90712",
)
# Captured at import, before conftest's autouse fixture fakes it.
REAL_GEOCODE = geocoding.geocode


@pytest.fixture(name="real_geocode")
def real_geocode_fixture(monkeypatch):
    """The real geocode function, without the rate-limit sleeps."""
    monkeypatch.setattr(geocoding.time, "sleep", lambda seconds: None)
    return REAL_GEOCODE


def respond_with(monkeypatch, response):
    requests = []

    def fake_get(url, **kwargs):
        requests.append(kwargs)
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(geocoding.httpx, "get", fake_get)
    return requests


def json_response(body, status_code=200):
    request = httpx.Request("GET", geocoding.GEOCODER_URL)
    return httpx.Response(status_code, json=body, request=request)


def test_geocode_returns_first_match(monkeypatch, real_geocode):
    requests = respond_with(
        monkeypatch, json_response([{"lat": "33.83", "lon": "-118.14"}])
    )

    assert real_geocode(LOCATION) == (33.83, -118.14)
    assert requests[0]["params"]["street"] == "2500 E Carson St"
    assert requests[0]["params"]["postalcode"] == "90712"
    assert requests[0]["headers"]["User-Agent"] == geocoding.USER_AGENT


@pytest.mark.parametrize(
    "response",
    [
        json_response([]),
        json_response([{"display_name": "no coordinates"}]),
        json_response({"error": "bad"}),
        json_response([], status_code=503),
        httpx.ConnectError("offline"),
    ],
)
def test_geocode_returns_none_when_not_found(
    monkeypatch, real_geocode, response
):
    respond_with(monkeypatch, response)

    assert real_geocode(LOCATION) is None

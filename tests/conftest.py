import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app import geocoding
from app.api.v1 import events, locations, sync
from app.main import app

FAKE_COORDINATES = geocoding.Coordinates(33.8303, -118.1386)


@pytest.fixture(name="engine")
def engine_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    yield engine
    SQLModel.metadata.drop_all(engine)


@pytest.fixture(autouse=True)
def override_engine(engine, monkeypatch):
    monkeypatch.setattr(events, "engine", engine)
    monkeypatch.setattr(locations, "engine", engine)
    monkeypatch.setattr(sync, "engine", engine)


@pytest.fixture(name="client")
def client_fixture():
    return TestClient(app)


@pytest.fixture(name="geocoded", autouse=True)
def fake_geocoder_fixture(monkeypatch):
    """Replace the geocoder so tests never hit the network.

    Returns the location names it was asked about; add names to its
    `failing` set to make those lookups return None.
    """
    calls = GeocoderCalls()

    def fake_geocode(location):
        calls.append(location.name)
        if location.name in calls.failing:
            return None
        return FAKE_COORDINATES

    monkeypatch.setattr(geocoding, "geocode", fake_geocode)
    return calls


class GeocoderCalls(list):
    """Names the fake geocoder was asked about, plus names to fail."""

    def __init__(self):
        super().__init__()
        self.failing: set[str] = set()

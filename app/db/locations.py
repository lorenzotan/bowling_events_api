"""Location lookups shared by the CSV importer and the API routers."""

from collections.abc import Iterable

from sqlmodel import Session, select

from app import geocoding
from app.db.models import Location, LocationCreate


def find_location(session: Session, name: str) -> Location | None:
    """Return the location with exactly this name, if there is one."""
    statement = select(Location).where(Location.name == name)
    return session.exec(statement).first()


def get_or_create_location(
    session: Session, body: LocationCreate
) -> tuple[Location, bool]:
    """Find a location by name, adding it if it's new.

    Returns the location and whether it was created. New locations are
    flushed so they have an id, but not committed.
    """
    location = find_location(session, body.name)
    if location is not None:
        return location, False
    location = Location.model_validate(body)
    session.add(location)
    session.flush()
    return location, True


def add_missing_coordinates(locations: Iterable[Location]) -> list[Location]:
    """Geocode locations that have no coordinates yet.

    Locations that already have coordinates are left alone, so ones
    fixed by hand stay fixed. Returns the locations that still have no
    coordinates afterwards.
    """
    still_missing = []
    for location in locations:
        if location.latitude is not None and location.longitude is not None:
            continue
        coordinates = geocoding.geocode(location)
        if coordinates is None:
            still_missing.append(location)
            continue
        location.latitude, location.longitude = coordinates
    return still_missing

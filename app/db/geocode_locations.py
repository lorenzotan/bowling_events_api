"""Geocode every stored location that has no map coordinates yet.

Sync and POST /locations/ geocode as they go; this catches locations
added before coordinates existed, or ones no scraper lists. Locations
that still can't be found are printed so they can be fixed by hand
with PATCH /api/v1/locations/{id}.

Usage:
    uv run python -m app.db.geocode_locations
"""

import sys

from sqlmodel import Session, select

from app.db.database import engine
from app.db.locations import add_missing_coordinates
from app.db.models import Location


def main() -> None:
    """Fill in missing coordinates and report what's still missing."""
    with Session(engine) as session:
        statement = select(Location).where(
            Location.latitude.is_(None) | Location.longitude.is_(None)
        )
        locations = session.exec(statement).all()
        missing = add_missing_coordinates(locations)
        session.commit()
        print(f"Geocoded {len(locations) - len(missing)} of {len(locations)}")
        for location in missing:
            print(
                f"  not found: #{location.id} {location.name},"
                f" {location.address}, {location.city}, {location.state}"
            )
    if missing:
        sys.exit(1)


if __name__ == "__main__":
    main()

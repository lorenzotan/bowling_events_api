from fastapi import APIRouter, FastAPI, HTTPException
from sqlmodel import Session, select

from app.db.database import engine
from app.db.locations import add_missing_coordinates
from app.db.models import (
    Location,
    LocationCoordinates,
    LocationCreate,
    LocationPublic,
)

app = FastAPI()
router = APIRouter(prefix="/api/v1")


@router.post("/locations/", tags=["locations"])
def write_location(body: LocationCreate) -> LocationPublic:
    """Add a location, geocoding its address unless coordinates are given.

    A plain def so FastAPI runs it in a worker thread: geocoding blocks.
    """
    location = Location.model_validate(body)
    add_missing_coordinates([location])
    with Session(engine) as session:
        session.add(location)
        session.commit()
        session.refresh(location)
        return location


@router.get("/locations/", tags=["locations"])
async def read_locations(
    missing_coordinates: bool = False,
) -> list[LocationPublic]:
    """Return every location, or only those with no map coordinates."""
    statement = select(Location).order_by(Location.name)
    if missing_coordinates:
        statement = statement.where(
            Location.latitude.is_(None) | Location.longitude.is_(None)
        )
    with Session(engine) as session:
        return session.exec(statement).all()


@router.patch("/locations/{location_id}", tags=["locations"])
async def set_location_coordinates(
    location_id: int, body: LocationCoordinates
) -> LocationPublic:
    """Set a location's map coordinates by hand.

    Used to fix locations whose address couldn't be geocoded.
    """
    with Session(engine) as session:
        location = session.get(Location, location_id)
        if location is None:
            raise HTTPException(status_code=404, detail="Location not found")
        location.sqlmodel_update(body.model_dump())
        session.commit()
        session.refresh(location)
        return location


"""
JSON Response Template
{
    "id": "<location_id>",
    "name": "<bowling_house_name>",
    "address": "<address>",
    "city": "<city>",
    "state": "<state>",
    "zip": "<zip_code>",
    "latitude": <latitude or null>,
    "longitude": <longitude or null>
}
"""

app.include_router(router)

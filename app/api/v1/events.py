from fastapi import APIRouter, FastAPI
from sqlalchemy.orm import selectinload
from sqlmodel import Session, select

from app.db.database import engine
from app.db.models import Event, EventCreate, EventPublic

app = FastAPI()
router = APIRouter(prefix="/api/v1")


@router.post("/events/")
async def write_event(body: EventCreate):
    event = Event.model_validate(body)
    with Session(engine) as session:
        session.add(event)
        session.commit()
        session.refresh(event)
        return event


@router.get("/events/", tags=["events"])
async def read_events(include_inactive: bool = False) -> list[EventPublic]:
    """Return events, soonest first, each with its location embedded.

    Events no longer listed by their source are left out unless
    include_inactive is true.
    """
    statement = (
        select(Event)
        .options(selectinload(Event.location))
        .order_by(Event.start_date)
    )
    if not include_inactive:
        statement = statement.where(Event.is_active)
    with Session(engine) as session:
        return session.exec(statement).all()


"""
JSON Response Template
{
    "id": "<event_id>",
    "name": "<event_name>",
    "category": "<category league|tournament>",
    "start_date": "<start_date>",
    "end_date": "<end_date>",
    "game_day": "<game_day>",
    "game_time": "<game_time>",
    "registration_url": "<url>",
    "subcategory": "<subcategory or null>",
    "description": "<description or null>",
    "image_url": "<image url or null>",
    "location_id": "<location_id>",
    "location": {
        "id": "<location_id>",
        "name": "<bowling_house_name>",
        "address": "<address>",
        "city": "<city>",
        "state": "<state>",
        "zip": "<zip_code>",
        "latitude": <latitude or null>,
        "longitude": <longitude or null>
    }
}
"""

app.include_router(router)

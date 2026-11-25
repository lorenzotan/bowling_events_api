from datetime import UTC, datetime

from fastapi import APIRouter, FastAPI
from sqlmodel import Session, select

from app.db.database import engine
from app.db.locations import add_missing_coordinates, get_or_create_location
from app.db.models import (
    Event,
    Location,
    LocationPublic,
    SyncEvent,
    SyncRequest,
    SyncResult,
)

app = FastAPI()
router = APIRouter(prefix="/api/v1")


@router.put("/sync/{source}", tags=["sync"])
def sync_source(source: str, body: SyncRequest) -> SyncResult:
    """Make the stored events for one source match what it lists now.

    Listed events are added or updated by their source_id. Events this
    source listed before but not now are kept and marked inactive.
    Events from other sources, or entered by hand, are left alone.
    Listed locations without map coordinates are geocoded; any that
    still have none are reported in missing_coordinates.

    A plain def so FastAPI runs it in a worker thread: geocoding blocks.
    """
    result = SyncResult()
    now = datetime.now(UTC)
    with Session(engine) as session:
        statement = select(Event).where(Event.source == source)
        stored = {e.source_id: e for e in session.exec(statement)}
        listed = set()
        location_ids = set()
        for item in body.events:
            event = _apply(session, source, item, stored, result)
            event.is_active = True
            event.last_seen_at = now
            listed.add(item.source_id)
            location_ids.add(event.location_id)
        for source_id, event in stored.items():
            if source_id not in listed and event.is_active:
                event.is_active = False
                result.deactivated += 1
        locations = session.exec(
            select(Location).where(Location.id.in_(location_ids))
        )
        missing = add_missing_coordinates(locations)
        session.commit()
        result.missing_coordinates = [
            LocationPublic.model_validate(location) for location in missing
        ]
    return result


def _apply(
    session: Session,
    source: str,
    item: SyncEvent,
    stored: dict[str | None, Event],
    result: SyncResult,
) -> Event:
    """Add or update the stored event for one listed item."""
    location, created = get_or_create_location(session, item.location)
    if created:
        result.locations_created += 1
    fields = item.model_dump(exclude={"location", "source_id"})
    fields["location_id"] = location.id
    event = stored.get(item.source_id)
    if event is None:
        event = Event.model_validate(
            {**fields, "source": source, "source_id": item.source_id}
        )
        session.add(event)
        stored[item.source_id] = event
        result.created += 1
    else:
        event.sqlmodel_update(fields)
        result.updated += 1
    return event


app.include_router(router)

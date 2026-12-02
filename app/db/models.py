from datetime import date, datetime, time

import sqlalchemy as sa
from sqlmodel import Field, Relationship, SQLModel


class LocationBase(SQLModel):
    """Fields shared by the Location table and its request model."""

    name: str
    address: str
    city: str
    state: str
    zip: str
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class Location(LocationBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    events: list["Event"] = Relationship(back_populates="location")


class LocationCreate(LocationBase):
    """Request body for POST /locations/."""


class LocationPublic(LocationBase):
    """Location as returned by the API."""

    id: int


class LocationCoordinates(SQLModel):
    """Request body for PATCH /locations/{id}: hand-set map coordinates."""

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class EventBase(SQLModel):
    """Fields shared by the Event table and its API response model."""

    name: str
    category: str
    start_date: date | None = None
    end_date: date | None = None
    game_day: str | None = None
    game_time: time | None = None
    registration_url: str | None = None
    # The source's finer type, e.g. "casual", "vegas", "senior".
    subcategory: str | None = None
    description: str | None = Field(default=None, sa_type=sa.Text)
    image_url: str | None = None
    location_id: int | None = Field(default=None, foreign_key="location.id")


class Event(EventBase, table=True):
    # Scraped events are identified by (source, source_id) so re-runs
    # update them; hand-entered events leave both empty.
    __table_args__ = (
        sa.UniqueConstraint(
            "source", "source_id", name="uq_event_source_source_id"
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    source: str | None = None
    source_id: str | None = None
    is_active: bool = Field(
        default=True, sa_column_kwargs={"server_default": sa.true()}
    )
    last_seen_at: datetime | None = Field(
        default=None, sa_type=sa.DateTime(timezone=True)
    )
    location: Location | None = Relationship(back_populates="events")


class EventCreate(EventBase):
    """Request body for POST /events/."""


class EventPublic(EventBase):
    """Event as returned by GET /events/, with its location embedded."""

    id: int
    is_active: bool
    location: Location | None = None


class SyncEvent(EventBase):
    """One scraped event in a PUT /sync/{source} request."""

    source_id: str
    location: LocationCreate
    location_id: None = None


class SyncRequest(SQLModel):
    """Every event currently listed by one source."""

    events: list[SyncEvent]


class SyncResult(SQLModel):
    """Counts of what a sync changed."""

    created: int = 0
    updated: int = 0
    deactivated: int = 0
    locations_created: int = 0
    # Listed locations whose address couldn't be turned into map
    # coordinates; they need fixing by hand (PATCH /locations/{id}).
    missing_coordinates: list[LocationPublic] = Field(default_factory=list)

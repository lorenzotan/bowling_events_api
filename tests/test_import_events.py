from datetime import date, time

import pytest
from sqlmodel import Session, select

from app.db.import_events import ImportFailedError, import_events
from app.db.models import Event, Location

CAL_BOWL = {
    "location_name": "Cal Bowl",
    "address": "2500 E Carson St",
    "city": "Lakewood",
    "state": "CA",
    "zip": "90712",
}


def make_row(**overrides):
    row = {
        "name": "Fall Classic Mixed League",
        "category": "league",
        "start_date": "2026-10-06",
        "end_date": "2027-03-30",
        "game_day": "Tuesday",
        "game_time": "18:30",
        "registration_url": "",
        **CAL_BOWL,
    }
    return {**row, **overrides}


def test_creates_new_location_and_links_event(engine):
    with Session(engine) as session:
        result = import_events([make_row()], session)
        session.commit()

        event = session.exec(select(Event)).one()
        assert result.created == 1
        assert result.locations_created == 1
        assert event.location.name == "Cal Bowl"
        assert event.start_date == date(2026, 10, 6)
        assert event.game_time == time(18, 30)


def test_reuses_existing_location_by_name(engine):
    with Session(engine) as session:
        session.add(
            Location(
                name="Cal Bowl",
                **{k: v for k, v in CAL_BOWL.items() if k != "location_name"},
            )
        )
        session.commit()

        # Address columns aren't needed when the location already exists.
        row = make_row(address="", city="", state="", zip="")
        result = import_events([row], session)
        session.commit()

        assert result.locations_created == 0
        assert len(session.exec(select(Location)).all()) == 1


def test_rerunning_skips_existing_events(engine):
    rows = [make_row(), make_row(name="Senior Sunday League")]
    with Session(engine) as session:
        import_events(rows, session)
        session.commit()
        result = import_events(rows, session)
        session.commit()

        assert result.created == 0
        assert result.skipped == 2
        assert len(session.exec(select(Event)).all()) == 2


def test_blank_cells_become_none(engine):
    row = make_row(end_date="", game_day=" ", game_time="")
    with Session(engine) as session:
        import_events([row], session)
        session.commit()

        event = session.exec(select(Event)).one()
        assert event.end_date is None
        assert event.game_day is None
        assert event.game_time is None
        assert event.registration_url is None


def test_bad_rows_are_reported_by_line_and_nothing_is_saved(engine):
    rows = [
        make_row(),
        make_row(start_date="not a date"),
        make_row(location_name="Unknown Lanes", address=""),
    ]
    with Session(engine) as session, pytest.raises(ImportFailedError) as exc:
        import_events(rows, session)

    errors = exc.value.errors
    assert len(errors) == 2
    assert errors[0].startswith("line 3:")
    assert errors[1].startswith("line 4:")
    assert "Unknown Lanes" in errors[1]
    with Session(engine) as session:
        assert session.exec(select(Event)).all() == []
        assert session.exec(select(Location)).all() == []

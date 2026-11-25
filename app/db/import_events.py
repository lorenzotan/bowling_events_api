"""Bulk-load events from a CSV file.

Each row is one event; its location is given by name and created on the
fly when the address columns are filled in. Re-running the same file
skips events that already exist, so imports are safe to repeat.

Usage:
    uv run python -m app.db.import_events data/events.csv [--dry-run]
"""

import argparse
import csv
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError
from sqlmodel import Session, select

from app.db.database import engine
from app.db.locations import find_location, get_or_create_location
from app.db.models import Event, EventCreate, Location, LocationCreate

# CSV line of the first data row (line 1 is the header).
FIRST_DATA_LINE = 2


class RowError(Exception):
    """A single CSV row that can't be imported."""


class ImportFailedError(Exception):
    """One or more rows failed; nothing should be committed."""

    def __init__(self, errors: list[str]):
        super().__init__(f"{len(errors)} row(s) failed")
        self.errors = errors


@dataclass
class ImportResult:
    """Counts of what an import added or skipped."""

    created: int = 0
    skipped: int = 0
    locations_created: int = 0


def import_events(
    rows: Iterable[dict[str, str]], session: Session
) -> ImportResult:
    """Add events from CSV rows to the session without committing.

    Every row is checked before returning; if any fail, raise
    ImportFailedError listing each failure by CSV line number so the
    caller can roll back the whole file.
    """
    result = ImportResult()
    errors = []
    for line, raw in enumerate(rows, start=FIRST_DATA_LINE):
        try:
            _import_row(_clean_row(raw), session, result)
        except (RowError, ValidationError) as exc:
            errors.append(f"line {line}: {exc}")
    if errors:
        raise ImportFailedError(errors)
    return result


def _clean_row(raw: dict[str, str]) -> dict[str, str | None]:
    """Strip whitespace and turn blank cells into None."""
    return {
        key.strip(): (value.strip() or None) if value else None
        for key, value in raw.items()
        if key
    }


def _import_row(
    row: dict[str, str | None], session: Session, result: ImportResult
) -> None:
    location = _resolve_location(row, session, result)
    body = EventCreate.model_validate({**row, "location_id": location.id})
    event = Event.model_validate(body)
    if _is_duplicate(event, session):
        result.skipped += 1
        return
    session.add(event)
    result.created += 1


def _resolve_location(
    row: dict[str, str | None], session: Session, result: ImportResult
) -> Location:
    """Find the row's location by name, creating it if it's new."""
    name = row.get("location_name")
    if name is None:
        raise RowError("location_name is required")
    location = find_location(session, name)
    if location is not None:
        return location
    try:
        body = LocationCreate.model_validate({**row, "name": name})
    except ValidationError as exc:
        raise RowError(
            f"location {name!r} is not in the database; "
            "address, city, state and zip are required to create it"
        ) from exc
    location, _ = get_or_create_location(session, body)
    result.locations_created += 1
    return location


def _is_duplicate(event: Event, session: Session) -> bool:
    statement = select(Event).where(
        Event.name == event.name,
        Event.start_date == event.start_date,
        Event.location_id == event.location_id,
    )
    return session.exec(statement).first() is not None


def main() -> None:
    """Import the CSV named on the command line."""
    parser = argparse.ArgumentParser(description="Bulk-load events.")
    parser.add_argument("path", type=Path, help="CSV file to import")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate and report, but don't save anything",
    )
    args = parser.parse_args()

    # The shared engine echoes SQL, which buries the import report.
    engine.echo = False
    # utf-8-sig drops the byte-order mark Excel adds to exported CSVs.
    with (
        args.path.open(newline="", encoding="utf-8-sig") as csv_file,
        Session(engine) as session,
    ):
        try:
            result = import_events(csv.DictReader(csv_file), session)
        except ImportFailedError as exc:
            print("\n".join(exc.errors), file=sys.stderr)
            sys.exit(f"Import failed: {exc}. Nothing was saved.")
        if args.dry_run:
            session.rollback()
        else:
            session.commit()

    prefix = "Dry run — would add" if args.dry_run else "Added"
    print(
        f"{prefix} {result.created} event(s) and "
        f"{result.locations_created} location(s); "
        f"skipped {result.skipped} existing event(s)."
    )


if __name__ == "__main__":
    main()

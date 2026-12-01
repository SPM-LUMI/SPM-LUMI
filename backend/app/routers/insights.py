"""Review statistics and CSV export for a store's events (the dashboard's Insights page).

Days are calendar days in Tashkent time, the timezone the dashboard shows.
"""

import csv
import io
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Camera, Event, EventStatus, Store
from app.schemas import CameraStats, DayStats, EventStats, StatusCounts
from app.security import get_current_store

router = APIRouter(prefix="/events", tags=["insights"])

# Uzbekistan is UTC+5 all year (no daylight saving), so a fixed offset needs no timezone database.
TASHKENT = timezone(timedelta(hours=5))
DEFAULT_DAYS = 30
MAX_DAYS = 366
MIN_DATE = date(2000, 1, 1)
MAX_DATE = date(2100, 12, 31)
CSV_COLUMNS = ["event_id", "started_at", "camera_id", "camera_name", "score", "status", "reviewed_by", "reviewed_at"]
# A spreadsheet may run a cell as a formula if it starts with one of these.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def date_range(
    date_from: date | None = Query(default=None, ge=MIN_DATE, le=MAX_DATE, description="First day, inclusive"),
    date_to: date | None = Query(default=None, ge=MIN_DATE, le=MAX_DATE, description="Last day, inclusive"),
) -> tuple[date, date]:
    """Dependency: the requested days. Defaults to the 30 days ending today (or at date_to)."""
    last = date_to or datetime.now(TASHKENT).date()
    first = date_from or last - timedelta(days=DEFAULT_DAYS - 1)
    if first > last:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "date_from must not be after date_to")
    if (last - first).days >= MAX_DAYS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Choose at most {MAX_DAYS} days")
    return first, last


def events_between(query: Select, store: Store, first: date, last: date) -> Select:
    """Limit a query on events to this store and to the days first..last."""
    start = datetime.combine(first, time.min, TASHKENT).astimezone(timezone.utc)
    end = datetime.combine(last + timedelta(days=1), time.min, TASHKENT).astimezone(timezone.utc)
    return query.join(Camera, Event.camera_id == Camera.id).where(
        Camera.store_id == store.id, Event.started_at >= start, Event.started_at < end
    )


def local_time(value: datetime) -> datetime:
    # SQLite (tests) drops the timezone; stored values are UTC.
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(TASHKENT)


def count_statuses(statuses: Counter) -> dict:
    pending = statuses[EventStatus.pending]
    confirmed = statuses[EventStatus.confirmed]
    dismissed = statuses[EventStatus.dismissed]
    reviewed = confirmed + dismissed
    return {
        "total": pending + reviewed,
        "pending": pending,
        "confirmed": confirmed,
        "dismissed": dismissed,
        # Unknown (not zero) until somebody has reviewed something.
        "false_alarm_rate": dismissed / reviewed if reviewed else None,
    }


@router.get("/stats", response_model=EventStats)
def event_stats(days: tuple[date, date] = Depends(date_range), store: Store = Depends(get_current_store),
                db: Session = Depends(get_db)):
    """Counts by review status: for the whole range, per camera and per day."""
    first, last = days
    cameras = db.scalars(select(Camera).where(Camera.store_id == store.id).order_by(Camera.name, Camera.id)).all()
    rows = db.execute(events_between(select(Event.camera_id, Event.started_at, Event.status), store, first, last))

    total: Counter = Counter()
    by_camera = {camera.id: Counter() for camera in cameras}
    by_day = {first + timedelta(days=i): Counter() for i in range((last - first).days + 1)}
    for camera_id, started_at, event_status in rows:
        total[event_status] += 1
        by_camera[camera_id][event_status] += 1
        by_day[local_time(started_at).date()][event_status] += 1

    return EventStats(
        date_from=first,
        date_to=last,
        totals=StatusCounts(**count_statuses(total)),
        cameras=[CameraStats(camera_id=c.id, camera_name=c.name, **count_statuses(by_camera[c.id])) for c in cameras],
        daily=[DayStats(date=day, **count_statuses(counts)) for day, counts in by_day.items()],
    )


def safe_cell(text: str) -> str:
    """Stop user-typed text from being run as a spreadsheet formula."""
    return f"'{text}" if text.startswith(FORMULA_PREFIXES) else text


@router.get("/export.csv", response_class=Response, responses={200: {"content": {"text/csv": {}}}})
def export_events(days: tuple[date, date] = Depends(date_range), store: Store = Depends(get_current_store),
                  db: Session = Depends(get_db)):
    """The range's events as a CSV file, oldest first. Times are in Tashkent time."""
    first, last = days
    query = events_between(select(Event, Camera.name), store, first, last).order_by(Event.started_at, Event.id)

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(CSV_COLUMNS)
    for event, camera_name in db.execute(query):
        writer.writerow([
            event.id, local_time(event.started_at).isoformat(), event.camera_id, safe_cell(camera_name),
            event.score, event.status.value, event.reviewed_by,
            local_time(event.reviewed_at).isoformat() if event.reviewed_at else None,
        ])

    return Response(
        out.getvalue().encode("utf-8-sig"),  # the BOM makes Excel read Cyrillic names correctly
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="lumi-events_{first}_{last}.csv"'},
    )

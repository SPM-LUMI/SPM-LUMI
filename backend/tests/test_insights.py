import csv
import io
import json
from datetime import datetime
from pathlib import Path

import pytest

from app.main import app
from app.routers.insights import CSV_COLUMNS, TASHKENT
from app.version import __version__
from tests.helpers import create_camera, create_event

RANGE = {"date_from": "2026-10-01", "date_to": "2026-10-31"}
NOTHING = {"total": 0, "pending": 0, "confirmed": 0, "dismissed": 0, "false_alarm_rate": None}


def get_stats(client, headers, **params):
    response = client.get("/events/stats", params={**RANGE, **params}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def get_csv(client, headers, **params):
    response = client.get("/events/export.csv", params={**RANGE, **params}, headers=headers)
    assert response.status_code == 200, response.text
    return list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))


def add_event(client, owner, camera, status=None, started_at="2026-10-15T10:00:00+00:00", **kwargs):
    event = create_event(client, owner, camera["id"], started_at=started_at, **kwargs)
    if status:
        response = client.post(f"/events/{event['id']}/review", json={"status": status}, headers=owner["headers"])
        assert response.status_code == 200
    return event


def counts(row):
    return {key: row[key] for key in NOTHING}


def test_stats_of_empty_range(client, owner):
    body = get_stats(client, owner["headers"])

    assert body["totals"] == NOTHING
    assert body["cameras"] == []
    assert len(body["daily"]) == 31
    assert all(counts(day) == NOTHING for day in body["daily"])


def test_stats_count_each_status(client, owner, camera):
    for status in ("confirmed", "dismissed", "dismissed", "dismissed", None):
        add_event(client, owner, camera, status)

    totals = get_stats(client, owner["headers"])["totals"]

    assert totals == {"total": 5, "pending": 1, "confirmed": 1, "dismissed": 3, "false_alarm_rate": 0.75}


@pytest.mark.parametrize(("status", "rate"), [(None, None), ("confirmed", 0.0), ("dismissed", 1.0)])
def test_false_alarm_rate_uses_reviewed_events_only(client, owner, camera, status, rate):
    add_event(client, owner, camera, status)

    assert get_stats(client, owner["headers"])["totals"]["false_alarm_rate"] == rate


def test_stats_per_camera_include_cameras_without_events(client, owner, camera):
    quiet = create_camera(client, owner, name="Back door")
    add_event(client, owner, camera, "dismissed")

    rows = get_stats(client, owner["headers"])["cameras"]

    names = [(r["camera_id"], r["camera_name"]) for r in rows]
    assert names == [(quiet["id"], "Back door"), (camera["id"], "Entrance")]
    assert counts(rows[0]) == NOTHING
    assert counts(rows[1]) == {"total": 1, "pending": 0, "confirmed": 0, "dismissed": 1, "false_alarm_rate": 1.0}


def test_days_are_tashkent_days(client, owner, camera):
    # 18:59 UTC is 23:59 in Tashkent; one minute later it is the next day there.
    add_event(client, owner, camera, started_at="2026-10-14T18:59:00+00:00")
    add_event(client, owner, camera, started_at="2026-10-14T19:00:00+00:00")

    daily = get_stats(client, owner["headers"], date_from="2026-10-14", date_to="2026-10-15")["daily"]

    assert [(d["date"], d["total"]) for d in daily] == [("2026-10-14", 1), ("2026-10-15", 1)]


def test_range_includes_both_end_days_and_nothing_else(client, owner, camera):
    for started_at in (
        "2026-09-30T18:59:59+00:00",  # 30 Sep in Tashkent: outside
        "2026-09-30T19:00:00+00:00",  # first moment of 1 Oct
        "2026-10-31T18:59:59+00:00",  # last second of 31 Oct
        "2026-10-31T19:00:00+00:00",  # 1 Nov: outside
    ):
        add_event(client, owner, camera, started_at=started_at)

    assert get_stats(client, owner["headers"])["totals"]["total"] == 2
    assert len(get_csv(client, owner["headers"])) == 2


def test_default_range_is_last_30_days(client, owner):
    before = datetime.now(TASHKENT).date()
    body = client.get("/events/stats", headers=owner["headers"]).json()
    after = datetime.now(TASHKENT).date()

    assert body["date_to"] in (before.isoformat(), after.isoformat())
    assert len(body["daily"]) == 30


def test_only_date_to_counts_back_30_days(client, owner):
    body = client.get("/events/stats", params={"date_to": "2026-10-30"}, headers=owner["headers"]).json()

    assert (body["date_from"], body["date_to"]) == ("2026-10-01", "2026-10-30")


def test_longest_allowed_range(client, owner):
    body = get_stats(client, owner["headers"], date_from="2028-01-01", date_to="2028-12-31")

    assert len(body["daily"]) == 366


@pytest.mark.parametrize("path", ["/events/stats", "/events/export.csv"])
@pytest.mark.parametrize("params", [
    {"date_from": "2026-10-02", "date_to": "2026-10-01"},
    {"date_from": "2026-01-01", "date_to": "2027-01-02"},
    {"date_from": "yesterday"},
    {"date_to": "0001-01-01"},
    {"date_to": "9999-12-31"},
])
def test_bad_range_is_422(client, owner, path, params):
    assert client.get(path, params=params, headers=owner["headers"]).status_code == 422


def test_staff_can_see_insights(client, staff, owner, camera):
    add_event(client, owner, camera)

    assert get_stats(client, staff)["totals"]["total"] == 1
    assert len(get_csv(client, staff)) == 1


def test_other_store_events_are_not_included(client, owner, camera, other_owner):
    add_event(client, owner, camera)

    assert get_stats(client, other_owner["headers"])["totals"] == NOTHING
    assert get_stats(client, other_owner["headers"])["cameras"] == []
    assert get_csv(client, other_owner["headers"]) == []


def test_export_is_a_csv_download(client, owner):
    response = client.get("/events/export.csv", params=RANGE, headers=owner["headers"])

    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert response.headers["content-disposition"] == 'attachment; filename="lumi-events_2026-10-01_2026-10-31.csv"'
    assert response.content.decode("utf-8-sig").splitlines() == [",".join(CSV_COLUMNS)]


def test_export_rows_are_oldest_first_in_tashkent_time(client, owner, camera):
    later = add_event(client, owner, camera, "confirmed", started_at="2026-10-20T10:00:00+00:00", score=0.8)
    earlier = add_event(client, owner, camera, started_at="2026-10-10T10:00:00+00:00")

    rows = get_csv(client, owner["headers"])

    assert [int(r["event_id"]) for r in rows] == [earlier["id"], later["id"]]
    assert rows[0] == {
        "event_id": str(earlier["id"]), "started_at": "2026-10-10T15:00:00+05:00",
        "camera_id": str(camera["id"]), "camera_name": "Entrance", "score": "0.9", "status": "pending",
        "reviewed_by": "", "reviewed_at": "",
    }
    assert rows[1]["status"] == "confirmed"
    assert rows[1]["score"] == "0.8"
    assert rows[1]["reviewed_by"] == str(client.get("/auth/me", headers=owner["headers"]).json()["id"])
    assert rows[1]["reviewed_at"].endswith("+05:00")


@pytest.mark.parametrize("name", ["=1+1", "+1", "-1", "@SUM(A1)", "\tx"])
def test_export_neutralises_spreadsheet_formulas(client, owner, name):
    camera = create_camera(client, owner, name=name)
    add_event(client, owner, camera)

    assert get_csv(client, owner["headers"])[0]["camera_name"] == f"'{name}"


@pytest.mark.parametrize("name", ['Aisle 3, "left"', "Касса №1", "Entrance = main"])
def test_export_keeps_ordinary_names(client, owner, name):
    camera = create_camera(client, owner, name=name)
    add_event(client, owner, camera)

    assert get_csv(client, owner["headers"])[0]["camera_name"] == name


def test_release_version_is_the_same_everywhere():
    root = Path(__file__).resolve().parents[2]
    package = json.loads((root / "frontend" / "package.json").read_text(encoding="utf-8"))

    assert app.version == __version__ == package["version"]
    assert f"[{__version__}]" in (root / "CHANGELOG.md").read_text(encoding="utf-8")

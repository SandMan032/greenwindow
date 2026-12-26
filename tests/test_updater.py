import json
from datetime import UTC, datetime, timedelta

from greenwindow.collector import slot_key
from greenwindow.readers import IST
from greenwindow.table import from_csv, to_csv
from greenwindow.updater import TABLE, update

NOW = datetime(2026, 12, 26, 14, 5, tzinfo=IST)


def fake_bucket(start, slots):
    """An empty table, and one reading every 5 minutes from `start`."""
    files = {TABLE: to_csv({})}
    for n in range(slots):
        when = (start + timedelta(minutes=5 * n)).astimezone(UTC)
        reading = {"slot_utc": when.isoformat(), "demand": 200000, "renewable": 50000}
        files[slot_key(when)] = json.dumps(reading)
    return files


def hours_in(files):
    return [hour.strftime("%H:%M") for hour in sorted(from_csv(files[TABLE]))]


def test_only_finished_indian_hours_are_added():
    files = fake_bucket(datetime(2026, 12, 26, 12, 0, tzinfo=IST), 26)
    update(NOW, 3, files.get, files.__setitem__)
    assert hours_in(files) == ["12:00", "13:00"]


def test_running_twice_changes_nothing():
    files = fake_bucket(datetime(2026, 12, 26, 12, 0, tzinfo=IST), 24)
    update(NOW, 3, files.get, files.__setitem__)
    once = files[TABLE]
    update(NOW, 3, files.get, files.__setitem__)
    assert files[TABLE] == once


def test_an_hour_with_many_missing_readings_is_left_out():
    files = fake_bucket(datetime(2026, 12, 26, 13, 0, tzinfo=IST), 8)
    update(NOW, 3, files.get, files.__setitem__)
    assert hours_in(files) == []

from datetime import UTC, datetime

from greenwindow.hourly import to_hours
from greenwindow.readers import IST, Reading


def at(hour, minute, demand=200, renewable=50):
    """A reading on 26 December 2026. The time is in UTC, like the collector's."""
    return Reading(datetime(2026, 12, 26, hour, minute, tzinfo=UTC), demand, renewable)


def test_utc_readings_land_in_the_right_indian_hour():
    hours = to_hours([at(7, 25), at(7, 35)], minimum=1)
    assert [row.when.astimezone(IST).hour for row in hours] == [12, 13]


def test_an_hour_is_the_average_of_its_readings():
    readings = [at(8, 0, 200, 50), at(8, 10, 210, 60), at(8, 20, 220, 70)]
    one_pm = datetime(2026, 12, 26, 13, tzinfo=IST)
    assert to_hours(readings) == [Reading(one_pm, 210, 60)]


def test_an_hour_with_too_few_readings_is_left_out():
    assert to_hours([at(8, 0), at(8, 10)]) == []

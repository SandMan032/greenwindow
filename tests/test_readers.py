from datetime import date, datetime

from greenwindow.readers import IST, Reading, read_merit, rows_to_readings

SUBTITLE = ["", "(A)", "(C)", "(D)"]


def test_read_merit():
    text = '{"slot_utc": "2026-12-26T07:35:00+00:00", "demand": 246579, "renewable": 62751}'
    reading = read_merit(text)
    assert reading.when.astimezone(IST).strftime("%H:%M") == "13:05"
    assert (reading.demand, reading.renewable) == (246.579, 62.751)


def test_report_columns_are_found_by_title():
    rows = [
        ["Date of Report", "", "", ""],
        ["TIME", "SOLAR\n(MW)", "DEMAND MET\n(MW)", "WIND\n(MW)"],
        SUBTITLE,
        ["13:15", 85000.0, 230000.0, 5000.0],
        ["*Others include biomass", "", "", ""],
    ]
    expected = Reading(datetime(2026, 12, 22, 13, 15, tzinfo=IST), 230.0, 90.0)
    assert rows_to_readings(rows, date(2026, 12, 22)) == [expected]


def test_an_empty_report_gives_no_readings():
    rows = [["TIME", "DEMAND", "WIND", "SOLAR"], SUBTITLE, ["", "", "", ""]]
    assert rows_to_readings(rows, date(2025, 7, 15)) == []

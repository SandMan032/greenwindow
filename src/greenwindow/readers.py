"""Readers: turn MERIT files and Grid-India reports into the same simple readings."""

import json
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import NamedTuple

IST = timezone(timedelta(hours=5, minutes=30))


class Reading(NamedTuple):
    """The grid at one moment. Power is in gigawatts."""

    when: datetime
    demand: float
    renewable: float  # solar and wind together


def read_merit(text):
    """One file saved by the collector -> one reading. Its time is in UTC."""
    data = json.loads(text)
    when = datetime.fromisoformat(data["slot_utc"])
    return Reading(when, data["demand"] / 1000, data["renewable"] / 1000)


def read_report(path):
    """One daily report (.xls) -> a list of readings, 15 minutes apart."""
    import xlrd  # only needed for reports, so the Lambda can do without it

    book = xlrd.open_workbook(path)
    sheet = book.sheet_by_name("TimeSeries")
    rows = [sheet.row_values(i) for i in range(sheet.nrows)]
    return rows_to_readings(rows, date.fromisoformat(Path(path).stem))


def rows_to_readings(rows, day):
    """Find the columns by their titles, because Grid-India moves them around."""
    top = next(i for i, row in enumerate(rows) if row[0] == "TIME")
    titles = [str(title).upper() for title in rows[top]]

    def column(name):
        return next(i for i, title in enumerate(titles) if title.startswith(name))

    demand, wind, solar = column("DEMAND"), column("WIND"), column("SOLAR")
    readings = []
    for row in rows[top + 1 :]:
        numbers = [row[demand], row[wind], row[solar]]
        if not all(isinstance(number, float) for number in numbers):
            continue  # a subtitle, a footnote or an empty line
        hour, minute = row[0].split(":")
        when = datetime.combine(day, time(int(hour), int(minute)), IST)
        renewable = (row[wind] + row[solar]) / 1000
        readings.append(Reading(when, row[demand] / 1000, renewable))
    return readings

"""Turn readings into one row per hour."""

from statistics import mean

from greenwindow.readers import IST, Reading


def to_hours(readings, minimum=3):
    """Average the readings of each Indian hour. Hours with too few are left out."""
    groups = {}
    for reading in readings:
        hour = reading.when.astimezone(IST).replace(minute=0, second=0, microsecond=0)
        groups.setdefault(hour, []).append(reading)

    hours = []
    for hour, group in groups.items():
        if len(group) >= minimum:
            demand = mean(reading.demand for reading in group)
            renewable = mean(reading.renewable for reading in group)
            hours.append(Reading(hour, demand, renewable))
    return hours

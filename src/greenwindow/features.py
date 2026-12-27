"""Inputs for the model. Training and the live forecaster both use this file."""

import pandas as pd

HOUR = pd.Timedelta(hours=1)

# The nine things the model gets to see.
INPUTS = [
    "two_days_ago",
    "last_week",
    "eight_days_ago",
    "today_vs_yesterday",
    "level_vs_last_week",
    "hour_of_day",
    "weekday",
    "day_of_year",
    "hours_ahead",
]


def load_net(path):
    """The net demand column of the clean table, one value per Indian hour."""
    table = pd.read_csv(path)
    hours = pd.to_datetime(table["hour"]).dt.tz_convert("Asia/Kolkata")
    return pd.Series(table["net_demand_gw"].values, index=hours).asfreq("h")


def make_inputs(net, starts):
    """One row per forecast: from each start hour, 1 to 24 hours ahead.

    A start is the last finished hour. Everything here is known at that moment, except
    `actual`, which is the answer. For a live forecast, `actual` is still empty.
    """
    day_average = net.rolling(24, min_periods=19).mean()
    level = day_average.reindex(starts).values
    level_last_week = day_average.reindex(starts - 168 * HOUR).values
    latest = net.reindex(starts).values
    latest_yesterday = net.reindex(starts - 24 * HOUR).values
    last_28_days = net.rolling(28 * 24, min_periods=300)
    quiet = last_28_days.quantile(0.05).reindex(starts).values
    busy = last_28_days.quantile(0.95).reindex(starts).values

    parts = []
    for ahead in range(1, 25):
        target = starts + ahead * HOUR
        yesterday = net.reindex(target - 24 * HOUR).values
        parts.append(
            pd.DataFrame(
                {
                    "start": starts,
                    "target": target,
                    "actual": net.reindex(target).values,
                    "yesterday": yesterday,
                    "quiet": quiet,
                    "busy": busy,
                    "two_days_ago": net.reindex(target - 48 * HOUR).values - yesterday,
                    "last_week": net.reindex(target - 168 * HOUR).values - yesterday,
                    "eight_days_ago": net.reindex(target - 192 * HOUR).values
                    - yesterday,
                    "today_vs_yesterday": latest - latest_yesterday,
                    "level_vs_last_week": level - level_last_week,
                    "hour_of_day": target.hour,
                    "weekday": target.day_of_week,
                    "day_of_year": target.day_of_year,
                    "hours_ahead": ahead,
                }
            )
        )
    return pd.concat(parts, ignore_index=True)

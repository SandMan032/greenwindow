"""The clean table: one row per hour, kept as a CSV file."""

import csv
import io
from datetime import datetime

from greenwindow.grid import net_demand

TITLES = ["hour", "demand_gw", "renewable_gw", "net_demand_gw", "source"]


def add_hours(table, hours, source):
    """Return the table with new hours put in. A report always beats MERIT."""
    table = dict(table)
    for row in hours:
        old = table.get(row.when)
        if old and old["source"] == "report" and source == "merit":
            continue
        # The two sources give solar and wind as one number, so wind is 0 here.
        net = net_demand(row.demand, row.renewable, 0)
        table[row.when] = {
            "hour": row.when.isoformat(),
            "demand_gw": round(row.demand, 3),
            "renewable_gw": round(row.renewable, 3),
            "net_demand_gw": round(net, 3),
            "source": source,
        }
    return table


def to_csv(table):
    """The table as CSV text, oldest hour first."""
    text = io.StringIO()
    writer = csv.DictWriter(text, TITLES, lineterminator="\n")
    writer.writeheader()
    writer.writerows(table[hour] for hour in sorted(table))
    return text.getvalue()


def from_csv(text):
    """CSV text back into a table."""
    table = {}
    for row in csv.DictReader(io.StringIO(text)):
        for title in TITLES[1:4]:
            row[title] = float(row[title])
        table[datetime.fromisoformat(row["hour"])] = row
    return table

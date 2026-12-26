from datetime import datetime

from greenwindow.readers import IST, Reading
from greenwindow.table import add_hours, from_csv, to_csv

ONE_PM = datetime(2026, 12, 23, 13, tzinfo=IST)
TWO_PM = datetime(2026, 12, 23, 14, tzinfo=IST)


def test_net_demand_is_worked_out():
    table = add_hours({}, [Reading(ONE_PM, 226.0, 93.0)], "report")
    assert table[ONE_PM]["net_demand_gw"] == 133.0


def test_the_report_wins_whichever_comes_first():
    report, merit = [Reading(ONE_PM, 226.0, 93.0)], [Reading(ONE_PM, 225.0, 92.0)]
    late = add_hours(add_hours({}, merit, "merit"), report, "report")
    early = add_hours(add_hours({}, report, "report"), merit, "merit")
    assert late == early
    assert late[ONE_PM]["demand_gw"] == 226.0


def test_adding_the_same_hour_twice_keeps_one_row():
    hours = [Reading(ONE_PM, 226.0, 93.0)]
    once = add_hours({}, hours, "merit")
    assert add_hours(once, hours, "merit") == once


def test_csv_there_and_back_in_order():
    hours = [Reading(TWO_PM, 220.0, 85.0), Reading(ONE_PM, 226.0, 93.0)]
    table = add_hours({}, hours, "report")
    text = to_csv(table)
    assert text.splitlines()[1] == "2026-12-23T13:00:00+05:30,226.0,93.0,133.0,report"
    assert from_csv(text) == table

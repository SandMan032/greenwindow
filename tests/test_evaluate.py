import pandas as pd

from greenwindow.evaluate import split

START = pd.date_range("2026-01-30", periods=72, freq="h", tz="Asia/Kolkata")
ROWS = pd.DataFrame({"start": START, "target": START + pd.Timedelta(hours=24)})
FEBRUARY = pd.Timestamp("2026-02-01", tz="Asia/Kolkata")


def test_we_only_learn_from_answers_that_were_already_known():
    past, _ = split(ROWS, FEBRUARY)
    assert len(past) == 24
    assert past["target"].max() < FEBRUARY


def test_we_are_tested_on_forecasts_made_in_the_month():
    _, test = split(ROWS, FEBRUARY)
    assert test["start"].min() == FEBRUARY
    assert len(test) == 24


def test_the_next_month_is_left_out():
    january = pd.Timestamp("2026-01-01", tz="Asia/Kolkata")
    _, test = split(ROWS, january)
    assert test["start"].max() < FEBRUARY

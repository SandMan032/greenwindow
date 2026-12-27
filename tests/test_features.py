import pandas as pd

from greenwindow.features import HOUR, INPUTS, make_inputs

HOURS = pd.date_range("2026-01-01", periods=60 * 24, freq="h", tz="Asia/Kolkata")
NET = pd.Series([float(n) for n in range(len(HOURS))], index=HOURS)
SIX_PM = pd.DatetimeIndex([pd.Timestamp("2026-02-20 18:00", tz="Asia/Kolkata")])


def test_there_are_24_forecasts_for_each_start():
    rows = make_inputs(NET, SIX_PM)
    assert list(rows["hours_ahead"]) == list(range(1, 25))
    assert rows["target"].iloc[0] == SIX_PM[0] + HOUR


def test_yesterday_is_24_hours_before_the_target():
    rows = make_inputs(NET, SIX_PM)
    assert (rows["actual"] - rows["yesterday"] == 24).all()


def test_no_input_changes_when_the_future_changes():
    future = NET.copy()
    future[future.index > SIX_PM[0]] = 999.0
    known = INPUTS + ["yesterday", "quiet", "busy"]
    before, after = make_inputs(NET, SIX_PM)[known], make_inputs(future, SIX_PM)[known]
    pd.testing.assert_frame_equal(before, after)

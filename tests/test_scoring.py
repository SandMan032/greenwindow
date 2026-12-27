import pandas as pd

from greenwindow.scoring import copy_last_week, copy_yesterday, limit_error, live_rule

ROWS = pd.DataFrame(
    {
        "actual": [180.0, 160.0],
        "yesterday": [170.0, 150.0],
        "last_week": [-10.0, 5.0],
        "today_vs_yesterday": [6.0, 6.0],
        "quiet": [140.0, 140.0],
        "busy": [220.0, 220.0],
    }
)


def test_copy_yesterday():
    assert list(copy_yesterday(ROWS)) == [170.0, 150.0]


def test_copy_last_week():
    assert list(copy_last_week(ROWS)) == [160.0, 155.0]


def test_live_rule_adds_todays_difference():
    assert list(live_rule(ROWS)) == [176.0, 156.0]


def test_a_perfect_forecast_has_no_error():
    assert limit_error(ROWS["actual"], ROWS) == 0


def test_limit_error_is_the_average_difference_in_workers():
    # Right answers: 10 and 15 workers. Forecast: 15 and 20 workers.
    assert limit_error(pd.Series([160.0, 140.0]), ROWS) == 5

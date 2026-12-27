"""Test the model on 2026, one month at a time, always on days it has not seen.

Run:  PYTHONPATH=src python -m greenwindow.evaluate data/clean/hourly.csv
"""

import sys

import pandas as pd

from greenwindow.features import load_net, make_inputs
from greenwindow.model import predict, train
from greenwindow.scoring import copy_yesterday, limit_error, live_rule

FIRST_MONTH = pd.Timestamp("2026-01-01", tz="Asia/Kolkata")
PASS_MARK = 15  # percent better than the best simple rule


def split(rows, month):
    """Rows to learn from (before the month) and rows to be tested on (in the month)."""
    next_month = month + pd.offsets.MonthBegin(1)
    past = rows[rows["target"] < month]
    test = rows[(rows["start"] >= month) & (rows["start"] < next_month)]
    return past, test


def evaluate(rows, live_start=True):
    """Train and test month by month, print the results and return the scores."""
    months, tested = [], []
    month = FIRST_MONTH
    print("Average error in workers\n\nmonth  copy yesterday  live rule  model")
    while month < rows["start"].max():
        past, test = split(rows, month)
        test = test.assign(model=predict(train(past, live_start), test))
        scores = compare(test)
        show(f"{month:%b}", scores)
        months.append(scores)
        tested.append(test)
        month += pd.offsets.MonthBegin(1)

    tested = pd.concat(tested)
    ahead = {
        hours: compare(tested[tested["hours_ahead"] == hours])
        for hours in (1, 3, 12, 24)
    }
    whole_day = compare(tested)
    print("\nhours ahead")
    for hours, scores in ahead.items():
        show(f"{hours}", scores)
    show("all", whole_day)

    better = 100 * (1 - whole_day[2] / min(whole_day[:2]))
    won = sum(model < min(rules) for *rules, model in months)
    passed = bool(better >= PASS_MARK and won > len(months) / 2)
    print(f"\n{better:.0f}% better than the best simple rule")
    print(f"{won} of {len(months)} months won")
    print("PASS" if passed else "FAIL")
    return {
        "whole_day_error": round(whole_day[2], 2),
        "next_hour_error": round(ahead[1][2], 2),
        "better_than_best_rule_percent": round(better),
        "months_won": f"{won} of {len(months)}",
        "passed": passed,
    }


def show(name, scores):
    print(f"{name:7}{scores[0]:13.2f}  {scores[1]:9.2f}  {scores[2]:5.2f}")


def load_rows(path):
    """All forecasts we know the answer to."""
    net = load_net(path)
    return make_inputs(net, net.index[8 * 24 :]).dropna()


def compare(rows):
    """Scores of the two simple rules and the model."""
    guesses = (copy_yesterday(rows), live_rule(rows), rows["model"])
    return [limit_error(guess, rows) for guess in guesses]


if __name__ == "__main__":
    evaluate(load_rows(sys.argv[1]))

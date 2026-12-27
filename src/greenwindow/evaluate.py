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


def main(path):
    net = load_net(path)
    rows = make_inputs(net, net.index[8 * 24 :]).dropna()
    months, tested = [], []
    month = FIRST_MONTH
    print("Average error in workers\n\nmonth  copy yesterday  live rule  model")
    while month < rows["start"].max():
        past, test = split(rows, month)
        test = test.assign(model=predict(train(past), test))
        scores = compare(test)
        print(f"{month:%b}    {scores[0]:14.2f}  {scores[1]:9.2f}  {scores[2]:5.2f}")
        months.append(scores)
        tested.append(test)
        month += pd.offsets.MonthBegin(1)

    tested = pd.concat(tested)
    print("\nhours ahead")
    for ahead in (1, 3, 6, 12, 24):
        scores = compare(tested[tested["hours_ahead"] == ahead])
        print(f"{ahead:<6} {scores[0]:14.2f}  {scores[1]:9.2f}  {scores[2]:5.2f}")

    scores = compare(tested)
    print(f"\nall    {scores[0]:14.2f}  {scores[1]:9.2f}  {scores[2]:5.2f}")
    better = 100 * (1 - scores[2] / min(scores[:2]))
    won = sum(model < min(rules) for *rules, model in months)
    passed = better >= PASS_MARK and won > len(months) / 2
    print(f"\n{better:.0f}% better than the best simple rule")
    print(f"{won} of {len(months)} months won")
    print("PASS" if passed else "FAIL")


def compare(rows):
    """Scores of the two simple rules and the model."""
    guesses = (copy_yesterday(rows), live_rule(rows), rows["model"])
    return [limit_error(guess, rows) for guess in guesses]


if __name__ == "__main__":
    main(sys.argv[1])

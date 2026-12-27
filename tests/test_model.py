import numpy as np
import pandas as pd

from greenwindow.features import make_inputs
from greenwindow.model import predict, train

HOURS = pd.date_range("2026-01-01", periods=60 * 24, freq="h", tz="Asia/Kolkata")


def test_the_model_learns_that_weekends_are_quieter():
    weekend = HOURS.day_of_week >= 5
    net = pd.Series(np.where(weekend, 160.0, 180.0), index=HOURS)
    rows = make_inputs(net, HOURS[30 * 24 : -24])
    model_error = np.abs(predict(train(rows), rows) - rows["actual"]).mean()
    rule_error = np.abs(rows["yesterday"] - rows["actual"]).mean()
    assert model_error < rule_error / 10


def test_training_twice_gives_the_same_model():
    noise = np.random.default_rng(0).normal(0, 5, len(HOURS))
    rows = make_inputs(pd.Series(180 + noise, index=HOURS), HOURS[30 * 24 : -24])
    assert np.array_equal(predict(train(rows), rows), predict(train(rows), rows))

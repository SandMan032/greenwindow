from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from greenwindow.features import INPUTS, make_inputs
from greenwindow.model import predict, train
from greenwindow.release import load_model, make_label, save_model

HOURS = pd.date_range("2026-01-01", periods=60 * 24, freq="h", tz="Asia/Kolkata")
NET = pd.Series(180 + 30 * np.sin(HOURS.hour / 24 * 2 * np.pi), index=HOURS)
ROWS = make_inputs(NET, HOURS[30 * 24 : -24])
SCORES = {"whole_day_error": 1.07, "passed": True}


def test_the_label_says_what_is_inside():
    label = make_label("v1", ROWS, SCORES)
    assert label["version"] == "v1"
    assert label["examples"] == len(ROWS)
    assert label["learned_until"] == "2026-03-01T23:00:00+05:30"
    assert label["inputs"] == INPUTS
    assert label["scores"] == SCORES


def test_the_label_says_when_it_was_trained():
    trained_at = datetime.fromisoformat(make_label("v1", ROWS, SCORES)["trained_at"])
    assert datetime.now(UTC) - trained_at < timedelta(minutes=1)


def test_a_saved_model_gives_the_same_forecast(tmp_path):
    model = train(ROWS)
    save_model(model, make_label("v1", ROWS, SCORES), tmp_path)
    loaded, label = load_model(tmp_path)
    assert np.array_equal(predict(loaded, ROWS), predict(model, ROWS))
    assert label["version"] == "v1"


def test_a_model_with_other_inputs_is_refused(tmp_path):
    label = make_label("v0", ROWS, SCORES) | {"inputs": ["temperature"]}
    save_model(train(ROWS), label, tmp_path)
    with pytest.raises(ValueError, match="different inputs"):
        load_model(tmp_path)

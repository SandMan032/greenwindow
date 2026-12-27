import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from greenwindow import service
from greenwindow.features import make_inputs
from greenwindow.model import train
from greenwindow.release import make_label, save_model

HOURS = pd.date_range("2026-01-01", periods=60 * 24, freq="h", tz="Asia/Kolkata")
NET = pd.Series(180 + 30 * np.sin(HOURS.hour / 24 * 2 * np.pi), index=HOURS)
JUST_AFTER = HOURS[-1] + pd.Timedelta(hours=1, minutes=5)


@pytest.fixture
def client(tmp_path, monkeypatch):
    """A service with a small model and a table that ended five minutes ago."""
    rows = make_inputs(NET, HOURS[30 * 24 : -24])
    save_model(train(rows), make_label("v1", rows, {"passed": True}), tmp_path)
    monkeypatch.setenv("MODEL", str(tmp_path))
    monkeypatch.setattr(service, "read_net", lambda: NET)
    monkeypatch.setattr(service, "now", lambda: JUST_AFTER)
    service.get_model.cache_clear()
    yield TestClient(service.app)
    service.get_model.cache_clear()


def test_health(client):
    reply = client.get("/health")
    assert reply.status_code == 200
    assert reply.json() == {"status": "ok"}


def test_version_gives_the_label(client):
    label = client.get("/version").json()
    assert label["version"] == "v1"
    assert label["scores"] == {"passed": True}


def test_forecast_covers_the_next_24_hours(client):
    reply = client.get("/forecast").json()
    assert reply["model"] == "v1"
    assert len(reply["hours"]) == 24
    assert reply["hours"][0]["hour"] == "2026-03-02T00:00:00+05:30"
    assert all(0 <= hour["worker_limit"] <= 20 for hour in reply["hours"])


def test_old_data_is_refused(client, monkeypatch):
    monkeypatch.setattr(service, "now", lambda: JUST_AFTER + pd.Timedelta(hours=3))
    reply = client.get("/forecast")
    assert reply.status_code == 503
    assert "3 hours old" in reply.json()["detail"]


def test_an_hour_without_yesterday_is_left_out(client, monkeypatch):
    holes = NET.copy()
    holes.iloc[-5] = np.nan
    monkeypatch.setattr(service, "read_net", lambda: holes)
    assert len(client.get("/forecast").json()["hours"]) == 23

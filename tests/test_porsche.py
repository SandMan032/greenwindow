import pytest

from jobs import porsche
from jobs.porsche import best_setup, lap_time


def test_lap_time_adds_up_every_metre(monkeypatch):
    monkeypatch.setattr(porsche, "TRACK", [("corner", 900), ("corner", 900)])
    assert lap_time(wing=0, gear=5, grip=1) == pytest.approx(60)  # 1800 m at 30 m/s


def test_lap_time_the_car_speeds_up_on_a_straight(monkeypatch):
    monkeypatch.setattr(porsche, "TRACK", [("straight", 900)])
    assert lap_time(wing=0, gear=5, grip=1) < 30  # slower than this at 30 m/s


def test_lap_time_a_wet_track_is_slower():
    assert lap_time(wing=50, gear=5, grip=0.6) > lap_time(wing=50, gear=5, grip=1)


@pytest.mark.parametrize("wing, gear", [(30, 7), (0, 1), (100, 20)])
def test_best_setup_finds_the_fastest(monkeypatch, wing, gear):
    def made_up_lap(w, g, grip):
        return 50 + abs(w - wing) + abs(g - gear)

    monkeypatch.setattr(porsche, "lap_time", made_up_lap)
    assert best_setup(grip=1) == (50, wing, gear)

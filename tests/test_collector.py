import json
from datetime import UTC, datetime

import pytest

from greenwindow import collector
from greenwindow.collector import collect, parse, problem, slot_key


def test_parse_reads_indian_commas():
    page = '<span class="counter">2,42,764</span> <span class="counter"> 94</span>'
    assert parse(page) == [242764, 94]


def test_parse_reads_negative_numbers():
    assert parse('<span class="counter">-1,250</span>') == [-1250]


def test_parse_finds_nothing_on_a_broken_page():
    assert parse("<h1>Service unavailable</h1>") == []


def test_slot_key_rounds_down_to_five_minutes():
    when = datetime(2026, 12, 24, 7, 37, tzinfo=UTC)
    assert slot_key(when) == "raw/merit/2026/12/24/0735.json"


def test_slot_key_just_after_midnight():
    when = datetime(2026, 12, 24, 0, 3, tzinfo=UTC)
    assert slot_key(when) == "raw/merit/2026/12/24/0000.json"


GOOD = [242764, 143407, 1494, 6327, 4430, 88583, 1, 3980, 2701]


def test_a_good_reading_has_no_problem():
    assert problem(GOOD) is None


def test_missing_numbers():
    assert problem(GOOD[:3]) == "expected 9 numbers, got 3"


def test_demand_out_of_range():
    assert problem([5] + GOOD[1:]) == "demand looks wrong: 5 MW"


def test_renewable_above_demand():
    assert problem([85000] + GOOD[1:]) == "renewable is above demand"


WHEN = datetime(2026, 12, 24, 7, 35, tzinfo=UTC)


def fake_page(numbers):
    return "".join(f'<span class="counter">{n:,}</span>' for n in numbers)


def test_collect_saves_one_file_even_if_it_runs_twice(monkeypatch):
    monkeypatch.setattr(collector, "fetch_page", lambda: fake_page(GOOD))
    files = {}
    collect(WHEN, files.__setitem__)
    collect(WHEN, files.__setitem__)
    assert list(files) == ["raw/merit/2026/12/24/0735.json"]
    assert json.loads(files["raw/merit/2026/12/24/0735.json"])["demand"] == 242764


def test_collect_keeps_a_broken_page_separately(monkeypatch):
    monkeypatch.setattr(collector, "fetch_page", lambda: "<h1>Error</h1>")
    files = {}
    with pytest.raises(ValueError, match="expected 9 numbers"):
        collect(WHEN, files.__setitem__)
    assert files == {"raw/merit-failed/2026/12/24/0735.html": "<h1>Error</h1>"}

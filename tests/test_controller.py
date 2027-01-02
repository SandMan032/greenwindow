from datetime import datetime, timedelta
from types import SimpleNamespace as Thing

from greenwindow.controller import get_forecast, limit_at, one_round, read_queue
from greenwindow.readers import IST

TEN = datetime(2026, 6, 1, 10, tzinfo=IST)


def item(name, suspend=True, finished=None, due=18, **notes):
    """A Job as the Kubernetes client gives it."""
    annotations = {
        "greenwindow/deadline": TEN.replace(hour=due).isoformat(),
        "greenwindow/minutes": "15",
    } | {f"greenwindow/{key}": value for key, value in notes.items()}
    conditions = [Thing(type=finished, status="True")] if finished else None
    return Thing(
        metadata=Thing(name=name, annotations=annotations),
        spec=Thing(suspend=suspend),
        status=Thing(conditions=conditions),
    )


class FakeKubernetes:
    def __init__(self, *items):
        self.items = items
        self.changes = []

    def list_namespaced_job(self, namespace, label_selector):
        assert (namespace, label_selector) == ("greenwindow", "app=worker")
        return Thing(items=self.items)

    def patch_namespaced_job(self, name, namespace, body):
        self.changes.append((name, body))


def test_the_limit_comes_from_the_current_hour():
    hours = [
        {"hour": (TEN + timedelta(hours=n)).isoformat(), "worker_limit": 10 + n}
        for n in range(3)
    ]
    forecast = {"hours": hours}
    assert limit_at(forecast, TEN + timedelta(minutes=59)) == 10
    assert limit_at(forecast, TEN + timedelta(hours=1)) == 11
    assert limit_at(forecast, TEN + timedelta(hours=3)) is None
    assert limit_at(None, TEN) is None


def test_no_forecaster_means_no_forecast():
    assert get_forecast("http://127.0.0.1:9") is None


def test_finished_jobs_are_not_counted():
    items = [
        item("waiting"),
        item("running", suspend=False),
        item("done", suspend=False, finished="Complete"),
        item("broken", suspend=False, finished="Failed"),
    ]
    running, waiting = read_queue(items)
    assert running == 1
    assert [job.name for job in waiting] == ["waiting"]


def test_a_job_with_wrong_notes_stays_waiting():
    items = [
        item("good"),
        item("bad", deadline="soon"),
        item("naive", deadline="2026-06-01T18:00"),
    ]
    items[1].metadata.annotations = None
    _, waiting = read_queue(items)
    assert [job.name for job in waiting] == ["good"]


def test_a_round_starts_the_right_jobs():
    api = FakeKubernetes(
        item("late", due=23), item("soon", due=12), item("busy", suspend=False)
    )
    assert one_round(api, limit=2, now=TEN, max_workers=20) == ["soon"]
    assert api.changes == [("soon", {"spec": {"suspend": False}})]


def test_high_priority_is_read_from_the_notes():
    api = FakeKubernetes(item("soon", due=12), item("vip", due=23, priority="high"))
    assert one_round(api, limit=1, now=TEN, max_workers=20) == ["vip"]


def test_without_a_limit_nothing_starts():
    api = FakeKubernetes(item("urgent", due=10))
    assert one_round(api, limit=None, now=TEN, max_workers=20) == []
    assert api.changes == []

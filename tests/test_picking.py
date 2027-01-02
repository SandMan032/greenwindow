from datetime import datetime, timedelta

from greenwindow.picking import Job, in_order, is_urgent, pick

TEN = datetime(2026, 6, 1, 10)  # it is 10 in the morning


def job(name, due, minutes=15, high=False):
    """A job due at this hour today."""
    return Job(name, TEN.replace(hour=due), timedelta(minutes=minutes), high)


def names(jobs):
    return [job.name for job in jobs]


def test_part1_a_job_with_time_left_can_wait():
    assert is_urgent(job("a", due=12, minutes=60), TEN) is False


def test_part1_a_job_with_no_time_left_is_urgent():
    assert is_urgent(job("a", due=12, minutes=120), TEN) is True


def test_part1_a_job_that_is_already_late_is_urgent():
    assert is_urgent(job("a", due=9), TEN) is True


def test_part2_the_earliest_deadline_goes_first():
    waiting = [job("a", 18), job("b", 12), job("c", 23)]
    assert names(in_order(waiting, TEN)) == ["b", "a", "c"]


def test_part2_high_priority_goes_before_an_earlier_deadline():
    waiting = [job("a", 12), job("b", 18, high=True), job("c", 15, high=True)]
    assert names(in_order(waiting, TEN)) == ["c", "b", "a"]


def test_part2_urgent_goes_before_high_priority():
    waiting = [job("a", 11, high=True), job("b", 18, minutes=8 * 60)]
    assert names(in_order(waiting, TEN)) == ["b", "a"]


def test_part3_fills_the_free_places():
    waiting = [job("a", 18), job("b", 12), job("c", 23)]
    assert names(pick(waiting, running=1, limit=3, now=TEN)) == ["b", "a"]


def test_part3_starts_nothing_when_it_is_full():
    waiting = [job("a", 18), job("b", 12)]
    assert pick(waiting, running=3, limit=3, now=TEN) == []


def test_part3_starts_nothing_when_the_limit_dropped_below_what_runs():
    assert pick([job("a", 18)], running=12, limit=4, now=TEN) == []


def test_part3_an_urgent_job_starts_even_at_limit_zero():
    waiting = [job("a", 18), job("b", 10)]
    assert names(pick(waiting, running=0, limit=0, now=TEN)) == ["b"]


def test_part3_an_urgent_job_takes_one_of_the_free_places():
    waiting = [job("a", 18), job("b", 10), job("c", 23)]
    assert names(pick(waiting, running=0, limit=2, now=TEN)) == ["b", "a"]


def test_part3_never_more_than_the_cluster_can_hold():
    waiting = [job("a", 10), job("b", 10), job("c", 10)]
    assert len(pick(waiting, running=4, limit=0, now=TEN, max_workers=5)) == 1


def test_part3_an_empty_queue_is_fine():
    assert pick([], running=0, limit=20, now=TEN) == []

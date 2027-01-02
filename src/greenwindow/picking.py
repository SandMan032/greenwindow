"""The controller's rule: which waiting jobs start now?"""

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class Job:
    """One piece of work in the queue."""

    name: str
    deadline: datetime  # when it has to be finished
    takes: timedelta  # how long it runs
    high: bool = False  # marked as high priority


def is_urgent(job, now):
    """True if the job would miss its deadline by waiting any longer."""
    return now + job.takes >= job.deadline


def in_order(waiting, now):
    """Urgent jobs first, then high priority, then the earliest deadline."""
    return sorted(
        waiting, key=lambda job: (not is_urgent(job, now), not job.high, job.deadline)
    )


def pick(waiting, running, limit, now, max_workers=20):
    """The jobs to start now. Running jobs are never stopped."""
    chosen = []
    for job in in_order(waiting, now):
        most = max_workers if is_urgent(job, now) else limit
        busy = running + len(chosen)
        if busy < most:
            chosen.append(job)
    return chosen

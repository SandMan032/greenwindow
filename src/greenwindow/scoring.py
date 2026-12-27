"""Simple rules to beat, and how wrong a forecast is."""

import numpy as np

from greenwindow.grid import worker_limit


def workers(net, rows):
    """Worker limit for each forecast."""
    each = zip(net, rows["quiet"], rows["busy"])
    return np.array([worker_limit(n, quiet, busy) for n, quiet, busy in each])


def copy_yesterday(rows):
    """Same as this hour yesterday."""
    return rows["yesterday"]


def copy_last_week(rows):
    """Same as this hour last week."""
    return rows["last_week"] + rows["yesterday"]


def live_rule(rows):
    """Yesterday, plus how different today is so far."""
    return rows["today_vs_yesterday"] + rows["yesterday"]


def limit_error(predicted, rows):
    """How many workers the limit is off by, on average."""
    ours = workers(predicted, rows)
    right = workers(rows["actual"], rows)
    return np.abs(ours - right).mean()

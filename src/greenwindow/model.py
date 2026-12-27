"""The forecast model: a starting guess, then small decision trees that correct it."""

from sklearn.ensemble import HistGradientBoostingRegressor

from greenwindow.features import INPUTS


def starting_guess(rows, keep):
    """Yesterday, plus the part of today's difference that still counts."""
    share = rows["hours_ahead"].map(keep)
    return rows["yesterday"] + rows["today_vs_yesterday"] * share


def train(rows, live_start=True):
    """Learn from rows that already have an answer.

    With live_start=False the starting guess is only yesterday. That was our first version.
    """
    rows = rows.dropna(subset=[*INPUTS, "yesterday", "actual"])

    # How much of today's difference is left after 1, 2, ... 24 hours?
    today = rows["today_vs_yesterday"]
    change = rows["actual"] - rows["yesterday"]
    ahead = rows["hours_ahead"]
    keep = (change * today).groupby(ahead).sum() / (today**2).groupby(ahead).sum()
    keep = keep.fillna(0).to_dict() if live_start else dict.fromkeys(range(1, 25), 0)

    trees = HistGradientBoostingRegressor(
        max_iter=200,
        learning_rate=0.07,
        max_depth=5,
        min_samples_leaf=100,
        random_state=0,
    )
    trees.fit(rows[INPUTS], rows["actual"] - starting_guess(rows, keep))
    return {"keep": keep, "trees": trees}


def predict(model, rows):
    """Net demand in GW for each row."""
    guess = starting_guess(rows, model["keep"])
    return guess + model["trees"].predict(rows[INPUTS])

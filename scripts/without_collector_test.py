"""What does the collector add to the 18:00 plan? Tested on 2026.

Run:  python3 scripts/without_collector_test.py
With the collector: finished hours up to 18:00 today. Without: only up to midnight, because the official
report for a day is published the next morning. Same model settings and same graded hours.
"""
import sys
sys.path.insert(0, "scripts")
import numpy as np
import pandas as pd
import worker_limit_test as t
from sklearn.ensemble import HistGradientBoostingRegressor

t.tidy = lambda s: s.sort_index().asfreq("h")
s, H = t.load_reports(), t.HOUR
day_mean = s.rolling(24, min_periods=19).mean()


def table(days, cut):
    """Plan made at 18:00 on each day, seeing values up to and including hour `cut`."""
    out = []
    for ahead in range(1, 25):
        plan = days + 18 * H
        time, last = plan + ahead * H, days + cut * H
        lag = np.where(time - 24 * H <= last, 24, 48)
        get = lambda h: s.reindex(time - pd.to_timedelta(h, unit="h")).values
        y = get(lag)
        level = day_mean.reindex(last).values - day_mean.reindex(last - 168 * H).values
        out.append(pd.DataFrame({"start": plan, "time": time, "actual": s.reindex(time).values, "y": y,
            "f1": get(np.full(len(days), 168)) - y, "f2": get(np.full(len(days), 192)) - y, "f3": get(lag + 24) - y,
            "f4": s.reindex(last).values - s.reindex(last - 24 * H).values, "f5": level,
            "f6": time.hour, "f7": time.dayofweek, "f8": time.dayofyear, "f9": ahead}))
    return pd.concat(out).dropna()


days = pd.date_range("2025-07-05", s.index[-1].normalize() - 24 * H, freq="D")
rolling = s.rolling(28 * 24, min_periods=300)
res = {}
for name, cut in {"with collector": 17, "without collector": -1}.items():
    d, parts = table(days, cut), []
    for m in pd.date_range("2026-01-01", s.index[-1], freq="MS"):
        train, test = d[d.time < m], d[(d.start >= m) & (d.start < m + pd.offsets.MonthBegin(1))].copy()
        model = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.07, max_depth=5,
                                              min_samples_leaf=100, random_state=0)
        model.fit(train[t.FEATURES], train.actual - train.y)
        test["ML"] = test.y + model.predict(test[t.FEATURES])
        parts.append(test)
    res[name] = pd.concat(parts).set_index("time")
both = res["with collector"].index.intersection(res["without collector"].index)
for name, r in res.items():
    r = r.loc[both].copy()
    for n, q in {"low": 0.05, "busy": 0.80, "high": 0.95}.items():
        r[n] = rolling.quantile(q).reindex(r.start).values
    a, busy = t.limit(r.actual, r), r.actual >= r.busy
    err = (t.limit(r.ML, r) - a).abs()
    print(f"{name:18} {len(r)} hours  worker-limit error {err.mean():.2f}  {(r.ML - r.actual).abs().mean():.1f} GW  "
          f"busy hours missed {100 * (r.ML < r.busy)[busy].mean():.0f}%  | copy newest day: {(t.limit(r.y, r) - a).abs().mean():.2f}")
    print("   by month", err.groupby(r.index.month).mean().round(2).tolist())

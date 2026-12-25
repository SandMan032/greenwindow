"""A new 24-hour forecast every hour: does the ML beat the live rule at every distance? 2026.

Run:  python3 scripts/hourly_forecast_test.py      (about 2 minutes)
Live rule: same hour yesterday + how different the latest finished hour is from yesterday.
ML: first learns how much of that difference still counts 1, 2, ... 24 hours later (one number per
hour ahead), then the trees learn the rest. Same nine inputs, same tree settings, daily reports only.
"""
import sys
sys.path.insert(0, "scripts")
import numpy as np
import pandas as pd
import worker_limit_test as t
from sklearn.ensemble import HistGradientBoostingRegressor

t.tidy = lambda s: s.sort_index().asfreq("h")
s, H = t.load_reports(), t.HOUR
d = t.table(s, pd.date_range("2025-07-03", s.index[-1] - 25 * H, freq="1h"))
d["live rule"] = d["copy yesterday"] + d.f4
rolling, out = s.rolling(28 * 24, min_periods=300), []
for m in pd.date_range("2026-01-01", s.index[-1], freq="MS"):
    train, test = d[d.time < m], d[(d.start >= m) & (d.start < m + pd.offsets.MonthBegin(1))].copy()
    change = train.actual - train["copy yesterday"]
    keep = (change * train.f4).groupby(train.f9).sum() / (train.f4 ** 2).groupby(train.f9).sum()
    base = lambda x: x["copy yesterday"] + x.f4 * x.f9.map(keep)
    model = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.07, max_depth=5,
                                          min_samples_leaf=100, random_state=0)
    model.fit(train[t.FEATURES], train.actual - base(train))
    test["ML"] = base(test) + model.predict(test[t.FEATURES])
    out.append(test)
r = pd.concat(out)
for n, q in {"low": 0.05, "busy": 0.80, "high": 0.95}.items():
    r[n] = rolling.quantile(q).reindex(r.start).values
r = r.dropna()
a = t.limit(r.actual, r)
names = ["copy yesterday", "live rule", "ML"]
e = pd.DataFrame({k: (t.limit(r[k], r) - a).abs() for k in names})
print("Worker-limit error by hours ahead\n" + e.groupby(r.f9).mean().round(2).to_string())
one = r.f9 == 1
m = e[one].groupby(r.time[one].dt.month).mean()
print("\nNext hour, by month\n" + m.round(2).to_string())
busy = one & (r.actual >= r.busy)
print("\nbusy hours missed, next hour:", {k: f"{100 * (r[k] < r.busy)[busy].mean():.1f}%" for k in names})
print("average over all 24 hours:", e.mean().round(2).to_dict())

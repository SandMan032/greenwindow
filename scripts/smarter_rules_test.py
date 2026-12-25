"""Can a smarter hand-written rule, one that knows about weekdays, match the ML? Tested on 2026.

Run:  python3 scripts/smarter_rules_test.py
"""
import sys
sys.path.insert(0, "scripts")
import numpy as np
import pandas as pd
import worker_limit_test as t

t.tidy = lambda s: s.sort_index().asfreq("h")
s, H = t.load_reports(), t.HOUR
r = t.run(s, pd.date_range("2026-01-01", s.index[-1], freq="MS"), "2025-07-03")
y, week = r["copy yesterday"], r["last week, level-adjusted"]
sun_mon = r.time.dt.dayofweek.isin([6, 0])
r["weekday switch"] = np.where(sun_mon, week, y)            # Sunday, Monday: last week, adjusted. Else: yesterday
past = lambda h: s.reindex(r.time - h * H).values
step = np.nanmean([past(168 * k) - past(168 * k + 24) for k in range(1, 5)], axis=0)
r["yesterday + usual weekday step"] = y + step              # usual change into this weekday, last 4 weeks
r["step on Sunday and Monday only"] = np.where(sun_mon, y + step, y)
r = r.dropna()
a, busy, month = t.limit(r.actual, r), r.actual >= r.busy, r.time.dt.month
err = {}
for k in ["copy yesterday", "weekday switch", "yesterday + usual weekday step", "step on Sunday and Monday only", "ML"]:
    err[k] = (t.limit(r[k], r) - a).abs()
    print(f"{k:32} error {err[k].mean():.2f}  {(r[k] - r.actual).abs().mean():.1f} GW  busy hours missed {100 * (r[k] < r.busy)[busy].mean():.0f}%")
m = pd.DataFrame(err).groupby(month).mean()
print(m.round(2).to_string())
best = min((k for k in err if k != "ML"), key=lambda k: err[k].mean())
print(f"best rule: {best}. ML {100 * (1 - err['ML'].mean() / err[best].mean()):.0f}% better, wins {(m['ML'] < m[best]).sum()} of {len(m)} months")

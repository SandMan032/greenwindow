"""The test GreenWindow has to pass: does ML set better hourly worker limits than simple rules?

Setup:  pip install pandas numpy scikit-learn xlrd python-calamine
Run:    python3 scripts/worker_limit_test.py          (2026, needs get_daily_reports.py first)
        python3 scripts/worker_limit_test.py --old    (Jan 2024 - Jun 2025, Grid-India dataset)

Every day at 18:00 we plan the next 24 hours. For each month the model trains only on earlier data.
Net demand = demand - solar - wind.

Pass mark, set before the first run: ML's worker-limit error is at least 15% below the best
simple rule over the whole test, and ML wins most months.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

PSP = Path(__file__).resolve().parents[1] / "data/raw/psp"
HOUR = pd.Timedelta(hours=1)
MAX_WORKERS = 20
RULES = ["copy yesterday", "copy last week", "fixed timetable", "last week, level-adjusted"]


# ---------- data ----------

def read_day(path):
    """One daily report -> 96 net demand values in GW, or None if the table is unusable."""
    import xlrd
    book = xlrd.open_workbook(path)
    names = [n for n in book.sheet_names() if "time" in n.lower()]
    if not names:
        return None
    sheet = book.sheet_by_name(names[0])
    rows = [sheet.row_values(i) for i in range(sheet.nrows)]
    rows = [[x if isinstance(x, float) else np.nan for x in r] for r in rows
            if sum(isinstance(x, float) and x > 60000 for x in r) >= 1]
    if len(rows) != 96:
        return None
    t = np.array(rows, dtype=float)
    # Grid-India has moved the columns more than once. Demand is always the third column. Wind and
    # solar sit side by side, and the report's own net demand column must equal demand - wind - solar.
    best = (0, None)
    for w in range(3, 8):
        for k in range(8, min(15, t.shape[1])):
            hits = (np.abs(t[:, 2] - t[:, w] - t[:, w + 1] - t[:, k]) < 30).sum()
            if hits > best[0]:
                best = (hits, w)
    if best[0] < 30:
        return None
    demand, wind, solar = t[:, 2], t[:, best[1]], t[:, best[1] + 1]
    good = (demand > 110e3) & (demand < 300e3) & (wind >= 0) & (wind < 60e3) & (solar < 130e3)
    hour = np.arange(96) // 4
    good &= ~((hour >= 9) & (hour < 15) & (solar < 5000))      # no solar at midday = bad reading
    return np.where(good, demand - wind - solar, np.nan) / 1000


def load_reports():
    files = sorted(PSP.glob("*.xls"))
    if not files:
        sys.exit("No reports in data/raw/psp. Run scripts/get_daily_reports.py 2025-06-25 first.")
    parts, bad = [], []
    for f in files:
        v = read_day(f)
        if v is None:
            bad.append(f.stem)
            continue
        q = pd.Series(v, index=pd.date_range(f.stem, periods=96, freq="15min"))
        h = q.resample("1h").mean()
        parts.append(h[q.resample("1h").count() >= 2])
    print(f"{len(files)} reports read, {len(bad)} unusable: {', '.join(bad) or 'none'}")
    return tidy(pd.concat(parts))


def tidy(s):
    s = s.sort_index().asfreq("h")
    spike = (s - (s.shift(1) + s.shift(-1)) / 2).abs() > 25
    s[spike] = np.nan
    return s.interpolate(limit=3, limit_area="inside")


# ---------- forecasts ----------

def table(s, starts):
    """One row per (plan time, hours ahead). Uses only values known at the plan time."""
    day_mean = s.rolling(24, min_periods=19).mean()
    level = day_mean.reindex(starts).values - day_mean.reindex(starts - 168 * HOUR).values
    out = []
    for ahead in range(1, 25):
        t = starts + ahead * HOUR
        past = lambda h: s.reindex(t - h * HOUR).values
        y = past(24)
        out.append(pd.DataFrame({
            "start": starts, "time": t, "actual": s.reindex(t).values, "copy yesterday": y,
            "copy last week": past(168), "last week, level-adjusted": past(168) + level,
            "fixed timetable": np.nanmean([past(24 * k) for k in range(1, 29)], axis=0),
            "f1": past(168) - y, "f2": past(192) - y, "f3": past(48) - y,
            "f4": s.reindex(starts).values - s.reindex(starts - 24 * HOUR).values, "f5": level,
            "f6": t.hour, "f7": t.dayofweek, "f8": t.dayofyear, "f9": ahead}))
    return pd.concat(out).dropna()


FEATURES = [f"f{i}" for i in range(1, 10)]


def run(s, months, train_from):
    results = []
    for month in months:
        train = table(s, pd.date_range(train_from, month - 25 * HOUR, freq="3h"))
        model = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.07, max_depth=5,
                                              min_samples_leaf=100, random_state=0)
        model.fit(train[FEATURES], train["actual"] - train["copy yesterday"])
        last = min(month + pd.offsets.MonthBegin(1), s.index[-1] + HOUR) - 25 * HOUR
        test = table(s, pd.date_range(month - 6 * HOUR, last, freq="24h"))   # 18:00 every day
        test["ML"] = test["copy yesterday"] + model.predict(test[FEATURES])
        test["month"] = f"{month:%Y-%m}"
        results.append(test)
    r = pd.concat(results)
    recent = s.rolling(28 * 24, min_periods=300)
    for name, q in {"low": 0.05, "busy": 0.80, "high": 0.95}.items():
        r[name] = recent.quantile(q).reindex(r["start"]).values
    return r


# ---------- scoring ----------

def limit(net, r):
    """Workers allowed: all of them at the quietest 5% of the last 28 days, none at the busiest 5%."""
    return MAX_WORKERS * ((r["high"] - net) / (r["high"] - r["low"])).clip(0, 1)


def score(r):
    busy = r["actual"] >= r["busy"]
    rows = {}
    for k in RULES + ["ML"]:
        rows[k] = {"worker-limit error": (limit(r[k], r) - limit(r["actual"], r)).abs().mean(),
                   "forecast error GW": (r[k] - r["actual"]).abs().mean(),
                   "busy hours missed %": 100 * (r[k] < r["busy"])[busy].mean()}
    return pd.DataFrame(rows).T


def main():
    if "--old" in sys.argv:
        import window_choice_test
        s = tidy(window_choice_test.load()["net"] / 1000)
        months, train_from = pd.date_range("2024-02-01", "2025-06-01", freq="MS"), "2021-10-01"
    else:
        s = load_reports()
        months, train_from = pd.date_range("2026-01-01", s.index[-1], freq="MS"), "2025-07-03"
    r = run(s, months, train_from)
    total = score(r)
    print(f"\n{len(r)} hours tested, {r['time'].min():%d %b %Y} to {r['time'].max():%d %b %Y}\n")
    print(total.round(2).to_string())
    monthly = r.groupby("month").apply(lambda m: score(m)["worker-limit error"], include_groups=False)
    print("\nWorker-limit error by month\n" + monthly.round(2).to_string())
    e = total["worker-limit error"]
    gain = 100 * (1 - e["ML"] / e[RULES].min())
    wins = (monthly["ML"] < monthly[RULES].min(axis=1)).sum()
    passed = gain >= 15 and wins > len(monthly) / 2
    print(f"\nML is {gain:.0f}% better than the best simple rule and wins {wins} of {len(monthly)} months: "
          f"{'PASS' if passed else 'FAIL'}")


if __name__ == "__main__":
    main()

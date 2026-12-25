"""Does ML help choose when flexible jobs should run? Tested on Grid-India history.

Setup:  pip install pandas numpy scikit-learn python-calamine
Run:    python3 scripts/window_choice_test.py      (a minute or two the first time)

Net demand = demand - solar - wind. It is what coal, hydro, gas and nuclear must supply.

Test 1  Forecast error for the next 24 hours, against simple rules.
Test 2  3-hour jobs with a 24-hour deadline: how much lower is net demand than "run now"?
Test 3  The same jobs in 2023, where the full power mix is known: is it also greener?

This is a feasibility check with a basic model, not the production model. No weather data.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import python_calamine
from sklearn.ensemble import HistGradientBoostingRegressor

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/grid-india"
CACHE = ROOT / "data/interim/grid_hourly.pkl"
PART_B = "January 2024- June 2025.xlsx"

# Column names in the monthly files start with these words
NAMES = {"TOTAL_THM_ONLY": "thermal", "TOTAL_NLDC_HYD": "hydro", "TOTAL_NLDC_GAS": "gas",
         "TOTAL_NLDC_NPC": "nuclear", "ALL_INDIA_WIND": "wind", "ALL_IND_SOLAR": "solar",
         "NLDC_DEMAND": "demand"}
MIX = ["thermal", "hydro", "gas", "nuclear", "wind", "solar"]
EF = {"thermal": 0.95, "gas": 0.45}     # PLACEHOLDER emission factors, tCO2/MWh
JOB_HOURS, DEADLINE_HOURS = 3, 24
ALMOST_EQUAL = 0.05                     # the "almost as quiet" allowance
WINTER = [11, 12, 1, 2]
HOUR = pd.Timedelta(hours=1)


# ---------- load and clean ----------

def load_month(path):
    """One monthly file (5-minute or 10-second readings) -> clean hourly averages."""
    rows = python_calamine.CalamineWorkbook.from_path(path).get_sheet_by_name("Sheet1").to_python()
    head = next(i for i in range(6) if any("NLDC_DEMAND" in str(x) for x in rows[i]))
    cols = {}
    for i, title in enumerate(map(str, rows[head])):
        for start, name in NAMES.items():
            if title.startswith(start):
                cols.setdefault(name, i)
    body = rows[head + 1:]
    df = pd.DataFrame({name: [r[i] for r in body] for name, i in cols.items()})
    df.index = pd.to_datetime([r[0] for r in body], errors="coerce")
    df = df[df.index.notna()].apply(pd.to_numeric, errors="coerce")
    # Throw away impossible readings before averaging
    good = (df.demand.between(80e3, 300e3) & (df.thermal > 40e3)
            & df.nuclear.between(1, 12e3) & (df.hydro > 300))
    five = df[good].resample("5min").median()
    hourly = five.resample("1h").mean()
    hourly[five.demand.resample("1h").count() < 6] = np.nan      # under half the hour is left
    return hourly


def load_part_b():
    """Jan 2024 - Jun 2025: already hourly, but some values are frozen."""
    rows = python_calamine.CalamineWorkbook.from_path(RAW / PART_B).get_sheet_by_name("Report").to_python()
    df = pd.DataFrame([r[:4] for r in rows[1:]], columns=["t", "demand", "wind", "solar"])
    df["t"] = pd.to_datetime(df.t, format="%d-%m-%Y %H:%M:%S", errors="coerce")
    df = df.dropna(subset=["t"]).set_index("t").apply(pd.to_numeric, errors="coerce")
    frozen = ((df.demand.diff() == 0) | (df.wind.diff() == 0)
              | ((df.solar.diff() == 0) & (df.solar > 1000)))
    df[frozen | ~df.demand.between(100e3, 270e3)] = np.nan
    return df


def load():
    if CACHE.exists():
        return pd.read_pickle(CACHE)
    months = [load_month(p) for p in sorted(RAW.glob("*.xlsx")) if p.name != PART_B]
    h = pd.concat(months + [load_part_b()]).sort_index()
    h = h[~h.index.duplicated()].asfreq("h")
    h["solar"] = h.solar.clip(lower=0)
    h = h.interpolate(limit=3, limit_area="inside")               # fill gaps up to 3 hours
    h["net"] = h.demand - h.solar - h.wind
    h["co2"] = sum(h[k] * f for k, f in EF.items()) / h[MIX].sum(axis=1, min_count=6) * 1000
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    h.to_pickle(CACHE)
    return h


# ---------- forecasting ----------

def make_table(s, starts):
    """One row per (start time, hours ahead). Uses only values known at the start time."""
    X, change, yesterday = [], [], []
    for ahead in range(1, 25):
        t = starts + ahead * HOUR
        y = s.reindex(t - 24 * HOUR).values
        X.append(pd.DataFrame({
            "last_week": s.reindex(t - 168 * HOUR).values - y,
            "last_week_day_before": s.reindex(t - 192 * HOUR).values - y,
            "two_days_ago": s.reindex(t - 48 * HOUR).values - y,
            "now_vs_yesterday": s.reindex(starts).values - s.reindex(starts - 24 * HOUR).values,
            "hour": t.hour, "weekday": t.dayofweek, "day_of_year": t.dayofyear, "ahead": ahead}))
        change.append(s.reindex(t).values - y)
        yesterday.append(y)
    return pd.concat(X), np.concatenate(change), np.concatenate(yesterday)


def forecast(s, train_from, train_to, starts):
    """Train on the past, forecast from every start. Returns tables: start x hours ahead 0..24."""
    X, change, _ = make_table(s, pd.date_range(train_from, train_to, freq="3h"))
    ok = ~np.isnan(change)
    model = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05,
                                          min_samples_leaf=200, random_state=0)
    model.fit(X[ok], change[ok])                  # learns the change from yesterday
    X, change, y = make_table(s, starts)

    def table(v):
        return np.c_[s.reindex(starts).values, v.reshape(24, -1).T]
    last_week = X["last_week"].values + y
    return {"actual": table(y + change), "yesterday": table(y),
            "last week": table(last_week), "ML": table(y + model.predict(X))}


# ---------- choosing a window ----------

def window_means(table):
    n = DEADLINE_HOURS - JOB_HOURS + 1
    return np.stack([table[:, i:i + JOB_HOURS].mean(axis=1) for i in range(n)], axis=1)


def start_hours(starts):
    n = DEADLINE_HOURS - JOB_HOURS + 1
    return np.stack([(starts + i * HOUR).hour for i in range(n)], axis=1)


def quiet_then_noon(net_windows, hours):
    """Among windows almost as quiet as the quietest, take the one nearest noon (11:00-14:00)."""
    limit = net_windows.min(axis=1, keepdims=True) * (1 + ALMOST_EQUAL)
    distance = np.abs(hours - 11)
    distance = np.minimum(distance, 24 - distance)
    return np.where(net_windows <= limit, distance, 99).argmin(axis=1)


def saved(windows, choice, mask):
    rows = np.arange(len(windows))
    return 100 * (1 - windows[rows, choice][mask].mean() / windows[:, 0][mask].mean())


def compare(name, f, starts, extra=None):
    ok = ~np.isnan(np.concatenate(list(f.values()) + ([extra] if extra is not None else []), axis=1)).any(axis=1)
    W = {k: window_means(v) for k, v in f.items()}
    hours = start_hours(starts)
    choice = {
        "always noon": (hours == 11).argmax(axis=1),
        "copy yesterday": W["yesterday"].argmin(axis=1),
        "ML": W["ML"].argmin(axis=1),
        "ML + green rule": quiet_then_noon(W["ML"], hours),
        "perfect forecast": W["actual"].argmin(axis=1)}
    winter = starts.month.isin(WINTER)
    summer = starts.month.isin(range(4, 10))
    parts = {"all": ok, "Nov-Feb": ok & winter, "Apr-Sep": ok & summer}
    print(f"\n{name}   ({ok.sum()} start times)")
    print(pd.DataFrame({p: {k: saved(W["actual"], c, m) for k, c in choice.items()}
                        for p, m in parts.items()}).round(1).to_string())
    if extra is not None:
        C = window_means(extra)
        choice["greenest possible"] = C.argmin(axis=1)
        print("\n  CO2 per unit, % cleaner than running now (minus = dirtier)")
        print(pd.DataFrame({p: {k: saved(C, c, m) for k, c in choice.items()}
                            for p, m in parts.items()}).round(1).to_string())


def error(f, k):
    return np.nanmean(np.abs(f[k] - f["actual"])[:, 1:]) / 1000


def main():
    h = load()
    s = h["net"]
    print(f"{len(h)} hours, {h.index[0]:%d %b %Y} to {h.index[-1]:%d %b %Y}, "
          f"{int(s.isna().sum())} hours of net demand still missing")

    print("\nTEST 1  Net demand forecast error, next 24 hours (GW, lower is better)")
    recent = pd.date_range("2024-01-10", "2025-06-22", freq="3h")
    y2025 = pd.date_range("2025-01-10", "2025-06-22", freq="3h")
    f = forecast(s, "2021-10-01", "2023-12-30", recent)
    runs = {"train to Dec 2023, test Jan 2024-Jun 2025": f,
            "train to Dec 2024, test Jan-Jun 2025": forecast(s, "2021-10-01", "2024-12-28", y2025),
            "train to Jun 2023, test Jan-Jun 2025 (18-month gap)": forecast(s, "2021-10-01", "2023-06-30", y2025)}
    for name, r in runs.items():
        print(f"  {name}: " + ", ".join(f"{k} {error(r, k):.2f}" for k in ["yesterday", "last week", "ML"]))

    print("\nTEST 2  Net demand while the job runs, % lower than running now")
    compare("Jan 2024 - Jun 2025", f, recent)

    print("\nTEST 3  2023, where the CO2 estimate exists")
    y2023 = pd.date_range("2023-01-01", "2023-12-29", freq="3h")
    co2 = np.stack([h.co2.reindex(y2023 + i * HOUR).values for i in range(25)], axis=1)
    compare("2023", forecast(s, "2021-10-01", "2022-12-28", y2023), y2023, extra=co2)


if __name__ == "__main__":
    main()

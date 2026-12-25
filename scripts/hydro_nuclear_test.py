"""Should hydro and nuclear be subtracted too, like solar and wind? Tested on 2023.

Run:  python3 scripts/hydro_nuclear_test.py      (needs the same setup as window_choice_test.py)

2023 is the last full year in the Grid-India files that lists hydro and nuclear.
"""
import numpy as np
import pandas as pd

import window_choice_test as w

TARGETS = {"demand - solar - wind (chosen)": [],
           "... - hydro": ["hydro"],
           "... - nuclear": ["nuclear"],
           "... - hydro - nuclear": ["hydro", "nuclear"]}


def main():
    h = w.load().loc[:"2023-12-31"]
    y = h.loc["2023"]

    print("How much each source moves inside a day in 2023 (GW)")
    for name in ["solar", "wind", "hydro", "nuclear"]:
        day = y[name].groupby(y.index.date)
        print(f"  {name:8} average {y[name].mean()/1e3:5.1f}   "
              f"typical daily swing {(day.max() - day.min()).median()/1e3:5.1f}")

    print("\nAverage by month (GW)")
    print((y[["hydro", "nuclear"]].groupby(y.index.month).mean() / 1e3).round(1).T.to_string())

    starts = pd.date_range("2023-01-01", "2023-12-29", freq="3h")
    co2 = np.stack([h.co2.reindex(starts + i * w.HOUR).values for i in range(25)], axis=1)
    runs = {name: w.forecast(h.net - h[cols].sum(axis=1, min_count=len(cols)) if cols else h.net,
                             "2021-10-01", "2022-12-28", starts) for name, cols in TARGETS.items()}
    everything = [v for f in runs.values() for v in f.values()] + [co2]
    ok = ~np.isnan(np.concatenate(everything, axis=1)).any(axis=1)

    first = next(iter(runs))
    net, c = w.window_means(runs[first]["actual"]), w.window_means(co2)
    base = w.window_means(runs[first]["ML"]).argmin(axis=1)
    print(f"\n3-hour jobs, 24-hour deadline, ML picks the window ({ok.sum()} start times)")
    for name, f in runs.items():
        pick = w.window_means(f["ML"]).argmin(axis=1)
        same = 100 * (np.abs(pick - base) <= 1)[ok].mean()
        print(f"  {name:32} net demand {w.saved(net, pick, ok):4.1f}% lower   "
              f"CO2 per unit {w.saved(c, pick, ok):4.1f}% cleaner   "
              f"same start within 1 h: {same:3.0f}%")


if __name__ == "__main__":
    main()

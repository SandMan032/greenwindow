"""Three claims about GreenWindow, tested on 2026 before we make them.

Run:  PYTHONPATH=src python scripts/claims_test.py      (under a minute)

The simulated controller works like the real one: a new forecast every hour, and it follows the
limit for the coming hour. One job is one worker for one hour. Months are never trained on themselves.

Pass marks, chosen before the first run:
  1. Work in the busiest hours is at least halved, compared with starting everything at once.
  2. The finish time of 100 worker-hours is off by 1 hour or less on average, and the model beats
     both simple rules and "carry on at the current pace".
  3. At least 80% of late-warnings are right, and at least 80% of late batches get a warning.
"""

import numpy as np
import pandas as pd

from greenwindow.evaluate import FIRST_MONTH, split
from greenwindow.features import load_net, make_inputs
from greenwindow.model import predict, train
from greenwindow.scoring import copy_yesterday, live_rule, workers

net = load_net("data/clean/hourly.csv")
rows = make_inputs(net, net.index[8 * 24 :]).dropna()
tested, month = [], FIRST_MONTH
while month < rows["start"].max():
    past, test = split(rows, month)
    tested.append(test.assign(model=predict(train(past), test)))
    month += pd.offsets.MonthBegin(1)
r = pd.concat(tested)
r["right"] = workers(r["actual"], r)
guesses = {"copy yesterday": copy_yesterday(r), "live rule": live_rule(r), "model": r["model"]}
for name, guess in guesses.items():
    r[name] = workers(guess, r)
plan = {name: r.pivot(index="start", columns="hours_ahead", values=name) for name in guesses}
nxt = r[r["hours_ahead"] == 1].set_index("target").sort_index()  # what the controller follows
nxt["is_busy"] = nxt["actual"] >= net.rolling(672, min_periods=300).quantile(0.8).reindex(nxt["start"]).values


def run_queue(arrivals, limits):
    """Workers used and jobs waiting each hour, first come first served."""
    used, waiting, queue = [], [], 0
    for new, limit in zip(arrivals, limits):
        queue += new
        run = min(queue, limit)
        queue -= run
        used.append(run)
        waiting.append(queue)
    return np.array(used), np.array(waiting)


print(f"{len(nxt)} hours of 2026\n\nCLAIM 1: work runs when the grid is quieter")
hour = nxt.index.hour
patterns = {
    "5 jobs every hour": np.full(len(nxt), 5),
    "12 jobs an hour, 9 am - 7 pm": np.where((hour >= 9) & (hour < 19), 12, 0),
    "100 jobs at 6 pm every day": np.where(hour == 18, 100, 0),
}
ok1 = True
for name, arrivals in patterns.items():
    line = []
    for limits in (np.full(len(nxt), 20), nxt["model"].values, nxt["right"].values):
        used, waiting = run_queue(arrivals, limits)
        busy = 100 * used[nxt["is_busy"]].sum() / used.sum()
        line.append((busy, (used * nxt["actual"]).sum() / used.sum(), waiting.sum() / used.sum()))
    now, ours, best = line
    ok1 &= ours[0] <= now[0] / 2
    print(f"  {name:30} busy-hour work {now[0]:4.1f}% -> {ours[0]:4.1f}% (perfect forecast {best[0]:.1f}%)"
          f"   average net demand {now[1]:.0f} -> {ours[1]:.0f} GW   extra wait {ours[2] - now[2]:.1f} h")

# What really happens: each later hour follows the newest forecast at that time.
table = plan["model"]
real = pd.DataFrame({h: nxt["model"].reindex(table.index + pd.Timedelta(hours=h)).values for h in range(1, 25)},
                    index=table.index)
keep = real.notna().all(axis=1) & table.notna().all(axis=1)
real = real[keep].values
plan = {name: p[keep].values for name, p in plan.items()}
plan["current pace"] = np.repeat(real[:, :1], 24, axis=1)


def finish(limits, need):
    """Hours until `need` worker-hours are done. 25 means not within a day."""
    done = limits.cumsum(axis=1) >= need[:, None] if np.ndim(need) else limits.cumsum(axis=1) >= need
    return np.where(done.any(axis=1), done.argmax(axis=1) + 1, 25)


print("\nCLAIM 2: we can say when a queue will be finished")
order, off = ["current pace", "copy yesterday", "live rule", "model"], {}
for need in (50, 100, 150):
    truth = finish(real, need)
    for name in order:
        guess = finish(plan[name], need)
        off[need, name] = np.abs(guess - truth).mean()
        if name == "model":
            close = 100 * (np.abs(guess - truth) <= 1).mean()
    print(f"  {need:3} worker-hours, off by hours: " + "  ".join(f"{n} {off[need, n]:.2f}" for n in order)
          + f"   (model within 1 hour: {close:.0f}%)")
ok2 = off[100, "model"] <= 1 and all(off[n, "model"] == min(off[n, o] for o in order) for n in (50, 100, 150))

print("\nCLAIM 3: we can warn that a batch will be late, and a higher priority helps")
rng = np.random.default_rng(0)
ahead_of_it, batch = rng.integers(20, 151, len(real)), 20
deadline = rng.integers(6, 25, len(real))
late = finish(real, ahead_of_it + batch) > deadline
for name in order:
    warn = finish(plan[name], ahead_of_it + batch) > deadline
    right, caught = 100 * late[warn].mean(), 100 * warn[late].mean()
    print(f"  {name:15} warnings that are right {right:3.0f}%   late batches caught {caught:3.0f}%")
ok3 = right >= 80 and caught >= 80
saved = 100 * (finish(real, np.full(len(real), batch))[late & warn] <= deadline[late & warn]).mean()
print(f"  {100 * late.mean():.0f}% of batches would be late. Moved to the front after a warning, {saved:.0f}% finish in time")

print("\nRESULT  " + "  ".join(f"claim {i}: {'PASS' if ok else 'FAIL'}" for i, ok in enumerate((ok1, ok2, ok3), 1)))

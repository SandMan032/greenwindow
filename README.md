# GreenWindow

GreenWindow forecasts pressure on India's power grid and sets how much flexible computing can run each
hour, scaling Kubernetes workers up when there is room and down at peak.

It also tells you, hours ahead, when waiting work will finish. If a job is going to be late, you can move
it to the front while there is still time.

> **Status: in development.** The idea has been tested on real 2026 grid data. The system described below
> is being built now. See [Progress](#progress).

## The problem

India's grid is not under the same pressure all day. Around midday, solar power covers a large part of
demand. A few hours later the sun sets, people come home, and other power plants have to make up the
difference quickly.

A lot of computing doesn't care about that. Simulations, model training and batch reports have to finish
by a deadline, but not at a particular minute. GreenWindow gives that work more machines when the grid has
room and fewer when it doesn't.

The number it forecasts is **net demand**: total demand minus solar and wind. That is what the rest of the
grid has to supply.

## How it works

```mermaid
flowchart LR
    M[MERIT India<br/>live readings] -->|every 5 minutes| C[Collector<br/>AWS Lambda]
    G[Grid-India<br/>daily reports] --> S[(S3)]
    C --> S
    S --> F1[Forecaster v1]
    S --> F2[Forecaster v2<br/>canary]
    F1 -->|18 workers| K[Controller]
    F2 -->|2 workers| K
    K -->|starts waiting jobs| W[Kubernetes Jobs<br/>0 to 20 workers]
```

1. **Collect.** A small Lambda function saves the grid's current readings every 5 minutes.
2. **Forecast.** Every hour, a model predicts net demand for the next 24 hours.
3. **Set the limit.** Each hour gets a worker limit from 0 to 20, based on how it compares with the last
   28 days. The quietest hours allow 20 workers and the busiest allow none.
4. **Run.** Jobs wait in Kubernetes as suspended Jobs. The controller starts them up to the limit, earliest
   deadline first. It never stops a running job, and a job about to miss its deadline is always started.
5. **Release safely.** A new model first controls 2 of the 20 workers. Both versions are graded against
   what the grid really did, and the better one takes over.

It runs in two modes: **live**, on the current grid, and **replay**, which plays a past day at high speed.

## Does it work?

These are tests on real 2026 grid data, not a running system. The model was always tested on months it had
not learned from.

### It keeps work out of the busiest hours

A simulated queue, compared with starting every job at once:

| Jobs arrive         | Work done in the busiest 20% of hours | With GreenWindow | Extra waiting |
| ------------------- | ------------------------------------- | ---------------- | ------------- |
| Evenly all day      | 20%                                   | **5%**           | 1.5 hours     |
| During office hours | 8%                                    | **3.5%**         | 0.9 hours     |
| 100 jobs at 6 pm    | 54%                                   | **5%**           | 7.4 hours     |

The price is waiting, so this suits work that can wait.

### It knows when a queue will finish

For 100 worker-hours of waiting work (10 workers for 10 hours, for example), GreenWindow's estimate is off by
about **half an hour** on average. Assuming that the current pace continues is off by almost 7 hours, because it
misses the evening slowdown.

When it warns that a batch will miss its deadline, it is right 95% of the time, and it catches 96% of the late
ones. Of the batches it warned about, 93% finish in time if they are moved to the front. The simulation assumes
jobs of about an hour each.

### How good is the model?

The score here is the average error in the hourly worker limit, from 0 to 20. Lower is better.

| Hours ahead | Copy yesterday | Yesterday + today's difference | Model    |
| ----------- | -------------- | ------------------------------ | -------- |
| 1           | 1.38           | **0.40**                       | 0.60     |
| 3           | 1.39           | 0.86                           | **0.83** |
| 12          | 1.39           | 1.60                           | **1.13** |
| 24          | 1.39           | 2.01                           | **1.22** |

- For the next hour or two, a one-line rule using the latest reading is better.
- Over all 24 hours it scores 1.07, which is 23% better than copying yesterday (1.39).
- It does not know about public holidays yet. Its worst day of 2026 was Republic Day, a Monday that behaved
  like a Sunday.

<details>
<summary>Run the tests yourself</summary>

You need Python 3.14. The reports are downloaded from Grid-India, one per day, so that step takes a while.

```bash
pip install -r requirements.txt xlrd
python scripts/get_daily_reports.py 2025-06-25
PYTHONPATH=src python scripts/build_table.py
PYTHONPATH=src python -m greenwindow.evaluate data/clean/hourly.csv
PYTHONPATH=src python scripts/claims_test.py
```

</details>

## Progress

- [x] Test the idea on real data
- [x] Shared code, tests and CI
- [x] Collector: live readings saved to S3
- [x] Clean hourly table
- [x] Forecast model and API
- [x] First run on Kubernetes
- [ ] Job queue and controller
- [ ] Replay and dashboard
- [ ] Canary releases with GitHub Actions
- [ ] Full demo on Amazon EKS

## Tools

Python, scikit-learn, FastAPI, Docker, Kubernetes, GitHub Actions, Terraform and AWS (Lambda, S3, ECR, EKS).

## Folders

| Folder             | What is in it                                                         |
| ------------------ | --------------------------------------------------------------------- |
| `src/greenwindow/` | Code shared by every part                                             |
| `scripts/`         | The tests that were run before building, to check that the idea works |
| `infra/`           | The AWS parts, written in Terraform                                   |
| `k8s/`             | The Kubernetes files                                                  |

## Limits

- This is a small demo. It does not change the grid, and it makes no claim about saving CO2 or money.
- The forecast does not use weather data or a holiday calendar yet.

## Data

Live readings come from [MERIT India](https://meritindia.in) and history from the daily reports by
[Grid-India](https://grid-india.in). GreenWindow is a student project and is not connected to either of
them. The data is not stored in this repo.

# GreenWindow

GreenWindow forecasts pressure on India's power grid and sets how much flexible computing can run each
hour, scaling Kubernetes workers up when there is room and down at peak.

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

## Does the forecast help?

This was tested before building anything. The model is a gradient-boosted tree model from scikit-learn. It
was tested on 2026, month by month, and each month it was trained only on earlier data.

The score is the average error in the hourly worker limit, on a scale of 0 to 20. Lower is better.

| Hours ahead | Copy yesterday | Yesterday + today's difference | Model    |
| ----------- | -------------- | ------------------------------ | -------- |
| 1           | 1.39           | **0.40**                       | 0.59     |
| 3           | 1.39           | 0.85                           | **0.82** |
| 12          | 1.39           | 1.59                           | **1.10** |
| 24          | 1.38           | 2.00                           | **1.19** |

- For the next hour or two, a one-line rule using the latest reading is better than the model.
- From three hours ahead the model is better, and the gap grows. The full 24 hours are needed to see when
  there will be room.
- Copying yesterday struggles most on Sundays and Mondays, when the kind of day changes.

<details>
<summary>Run the test yourself</summary>

You need Python 3. The reports are downloaded from Grid-India, one per day, so the first step takes a while.

```bash
pip install pandas numpy scikit-learn xlrd
python3 scripts/get_daily_reports.py 2025-06-25
python3 scripts/hourly_forecast_test.py
```

</details>

## Progress

- [x] Test the idea on real data
- [x] Shared code, tests and CI
- [ ] Collector: live readings saved to S3
- [ ] Clean hourly table
- [ ] Forecast model and API
- [ ] First run on Kubernetes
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

## Limits

- This is a small demo. It does not change the grid, and it makes no claim about saving CO2 or money.
- The forecast does not use weather data yet.

## Data

Live readings come from [MERIT India](https://meritindia.in) and history from the daily reports by
[Grid-India](https://grid-india.in). GreenWindow is a student project and is not connected to either of
them. The data is not stored in this repo.

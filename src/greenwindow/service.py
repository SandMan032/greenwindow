"""The forecaster: a small web service that says what the next 24 hours look like.

Run:  PYTHONPATH=src uvicorn greenwindow.service:app
"""

import io
import os
from functools import cache

import pandas as pd
from fastapi import FastAPI, HTTPException

from greenwindow.features import HOUR, load_net, make_inputs
from greenwindow.grid import worker_limit
from greenwindow.model import predict
from greenwindow.release import load_model

MAX_AGE = 2 * HOUR

app = FastAPI(title="GreenWindow forecaster")


@cache
def get_model():
    """The model and its label. They are read once, then remembered."""
    return load_model(os.environ.get("MODEL", "models/v1"))


def read_net():
    """Net demand from the clean table, on this computer or in S3."""
    path = os.environ.get("TABLE", "data/clean/hourly.csv")
    if not path.startswith("s3://"):
        return load_net(path)
    import boto3

    bucket, key = path.removeprefix("s3://").split("/", 1)
    file = boto3.client("s3").get_object(Bucket=bucket, Key=key)
    return load_net(io.BytesIO(file["Body"].read()))


def now():
    return pd.Timestamp.now(tz="Asia/Kolkata")


@app.get("/forecast")
def forecast():
    """Net demand and worker limit for each of the next 24 hours."""
    model, label = get_model()
    net = read_net()
    latest = net.last_valid_index()  # the last finished hour we know
    age = now() - (latest + HOUR)
    if age > MAX_AGE:
        message = (
            f"The newest data is {age / HOUR:.0f} hours old, so there is no forecast"
        )
        raise HTTPException(status_code=503, detail=message)

    rows = make_inputs(net, pd.DatetimeIndex([latest]))
    rows["net"] = predict(model, rows)
    rows = rows.dropna(subset=["net"])  # yesterday's value was missing
    hours = [
        {
            "hour": row.target.isoformat(),
            "net_demand_gw": round(row.net, 1),
            "worker_limit": worker_limit(row.net, row.quiet, row.busy),
        }
        for row in rows.itertuples()
    ]
    return {
        "model": label["version"],
        "made_at": now().isoformat(timespec="seconds"),
        "newest_data": latest.isoformat(),
        "hours": hours,
    }


@app.get("/health")
def health():
    """Ready to answer? It is, once the model has loaded."""
    get_model()
    return {"status": "ok"}


@app.get("/version")
def version():
    """Which model is this?"""
    _, label = get_model()
    return label

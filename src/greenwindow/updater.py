"""Updater: adds the newest finished hours to the clean table. Runs every hour."""

import os
from datetime import UTC, datetime, timedelta

from greenwindow.collector import slot_key
from greenwindow.hourly import to_hours
from greenwindow.readers import IST, read_merit
from greenwindow.table import add_hours, from_csv, to_csv

TABLE = "clean/hourly.csv"


def update(when, hours, read, save):
    """Redo the last few finished hours, so one missed run repairs itself.

    `read(key)` gives a file's text, or None if there is no such file.
    `save(key, text)` writes one file.
    """
    end = when.astimezone(IST).replace(minute=0, second=0, microsecond=0)
    slots = [end - timedelta(minutes=5 * n) for n in range(1, hours * 12 + 1)]
    files = [read(slot_key(slot.astimezone(UTC))) for slot in slots]
    readings = [read_merit(text) for text in files if text]
    new = to_hours(readings, minimum=9)  # at least 9 of the 12 readings

    table = add_hours(from_csv(read(TABLE)), new, "merit")
    save(TABLE, to_csv(table))
    return {"hours_added": len(new), "hours_in_table": len(table)}


def handler(event, context):
    """AWS Lambda starts here. The timer sends the time."""
    import boto3  # already installed on Lambda

    s3 = boto3.client("s3")
    bucket = os.environ["BUCKET"]

    def read(key):
        try:
            return s3.get_object(Bucket=bucket, Key=key)["Body"].read().decode()
        except s3.exceptions.NoSuchKey:
            return None

    def save(key, text):
        s3.put_object(Bucket=bucket, Key=key, Body=text.encode())

    when = datetime.fromisoformat(event["time"])
    return update(when, event.get("hours", 3), read, save)

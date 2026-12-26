"""Collector: saves MERIT India's current reading, one file per 5-minute slot."""

import json
import os
import re
import time
import urllib.request
from datetime import UTC, datetime

URL = "https://meritindia.in/Dashboard/BindAllIndiaMap"
AGENT = "GreenWindow student project (github.com/SandMan032/greenwindow)"
FIELDS = [
    "demand",
    "thermal",
    "gas",
    "nuclear",
    "hydro",
    "renewable",
    "storage",
    "other",
    "transnational",
]


def fetch_page():
    """Download the page with the current numbers. Tries three times."""
    request = urllib.request.Request(URL, headers={"User-Agent": AGENT})
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.read().decode("utf-8", "replace")
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2)


def parse(page):
    """Pull the numbers out of the page, in megawatts: "2,42,764" becomes 242764."""
    found = re.findall(r'class="counter">\s*(-?[\d,]+)', page)
    return [int(text.replace(",", "")) for text in found]


def slot_key(when):
    """File name for the 5-minute slot that a time falls in."""
    minute = when.minute // 5 * 5
    return when.strftime("raw/merit/%Y/%m/%d/%H") + f"{minute:02d}.json"


def problem(numbers):
    """Say what is wrong with a reading, or None if it looks fine."""
    if len(numbers) != len(FIELDS):
        return f"expected {len(FIELDS)} numbers, got {len(numbers)}"
    demand, renewable = numbers[0], numbers[5]
    if not 80_000 <= demand <= 400_000:
        return f"demand looks wrong: {demand} MW"
    if renewable > demand:
        return "renewable is above demand"
    return None


def collect(when, save):
    """Read the grid once and save it. `save(key, text)` writes one file."""
    key = slot_key(when)
    page = fetch_page()
    numbers = parse(page)
    wrong = problem(numbers)
    if wrong:
        failed = key.replace("raw/merit/", "raw/merit-failed/").replace(
            ".json", ".html"
        )
        save(failed, page)
        raise ValueError(wrong)
    reading = {
        "slot_utc": when.isoformat(),
        "fetched_utc": datetime.now(UTC).isoformat(),
    }
    reading.update(zip(FIELDS, numbers))
    save(key, json.dumps(reading))
    return key


def handler(event, context):
    """AWS Lambda starts here. The timer sends the time of the slot."""
    import boto3  # already installed on Lambda

    s3 = boto3.client("s3")
    bucket = os.environ["BUCKET"]

    def save(key, text):
        s3.put_object(Bucket=bucket, Key=key, Body=text.encode())

    return collect(datetime.fromisoformat(event["time"]), save)

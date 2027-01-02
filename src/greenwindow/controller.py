"""The controller: every 30 seconds, start as many waiting Jobs as the forecast allows.

It remembers nothing about the queue. Each round it reads the Jobs from Kubernetes, so a
restarted controller simply carries on.

Run:  python -m greenwindow.controller
"""

import json
import os
import time
from datetime import datetime, timedelta
from urllib.request import urlopen

from greenwindow.picking import Job, pick
from greenwindow.readers import IST

NAMESPACE = "greenwindow"
ASK_AGAIN = timedelta(minutes=5)  # how often to get a new forecast
HOUR = timedelta(hours=1)


def say(text):
    print(text, flush=True)  # without flush, the log would show it much later


def get_forecast(url):
    """The newest forecast, or None if the forecaster can't give one."""
    try:
        with urlopen(f"{url}/forecast", timeout=20) as reply:
            return json.load(reply)
    except OSError as error:
        say(f"No forecast: {error}")
        return None


def limit_at(forecast, now):
    """The worker limit for the current hour, or None if it isn't in the forecast."""
    for hour in forecast["hours"] if forecast else []:
        start = datetime.fromisoformat(hour["hour"])
        if start <= now < start + HOUR:
            return hour["worker_limit"]
    return None


def is_finished(item):
    """Did this Job succeed, or fail for good?"""
    return any(
        condition.type in ("Complete", "Failed") and condition.status == "True"
        for condition in item.status.conditions or []
    )


def read_job(item):
    """Turn a Kubernetes Job into one of ours. Its deadline is in its annotations."""
    notes = item.metadata.annotations or {}
    deadline = datetime.fromisoformat(notes["greenwindow/deadline"])
    if deadline.tzinfo is None:
        raise ValueError("the deadline has no time zone")
    minutes = int(notes["greenwindow/minutes"])
    high = notes.get("greenwindow/priority") == "high"
    return Job(item.metadata.name, deadline, timedelta(minutes=minutes), high)


def read_queue(items):
    """How many Jobs are running, and which ones are waiting."""
    running, waiting = 0, []
    for item in items:
        if is_finished(item):
            continue
        if not item.spec.suspend:
            running += 1
            continue
        try:
            waiting.append(read_job(item))
        except (KeyError, ValueError) as error:
            say(f"{item.metadata.name} stays waiting, its notes are wrong: {error}")
    return running, waiting


def one_round(api, limit, now, max_workers):
    """Look at the queue once and start what may start. Gives the started names."""
    jobs = api.list_namespaced_job(NAMESPACE, label_selector="app=worker")
    running, waiting = read_queue(jobs.items)
    if limit is None:  # no forecast: start nothing until there is one
        chosen = []
    else:
        chosen = pick(waiting, running, limit, now, max_workers)
    for job in chosen:
        api.patch_namespaced_job(job.name, NAMESPACE, {"spec": {"suspend": False}})
    names = [job.name for job in chosen]
    say(
        f"{now:%H:%M:%S} limit {limit}, running {running}, waiting {len(waiting)}, "
        f"started {len(names)}: {', '.join(names) or '-'}"
    )
    return names


def main():
    from kubernetes import client, config

    config.load_incluster_config()  # use the badge that Kubernetes put in this Pod
    api = client.BatchV1Api()
    url = os.environ["FORECASTER"]
    max_workers = int(os.environ["MAX_WORKERS"])
    seconds = int(os.environ["ROUND_SECONDS"])

    forecast, asked = None, None
    while True:
        now = datetime.now(IST)
        if forecast is None or now - asked >= ASK_AGAIN:
            forecast, asked = get_forecast(url), now
        one_round(api, limit_at(forecast, now), now, max_workers)
        time.sleep(seconds)


if __name__ == "__main__":
    main()

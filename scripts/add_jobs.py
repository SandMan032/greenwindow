"""Make a batch of waiting manatee Jobs. It only prints them, kubectl adds them to the cluster.

Run:  python scripts/add_jobs.py 10 | kubectl apply -f -
      python scripts/add_jobs.py 3 --urgent | kubectl apply -f -
"""

import argparse
import copy
from datetime import datetime, timedelta

import yaml

parser = argparse.ArgumentParser()
parser.add_argument("count", type=int)
parser.add_argument("--urgent", action="store_true", help="due right now")
args = parser.parse_args()

now = datetime.now().astimezone()
with open("k8s/jobs/manatees.yaml") as file:
    example = yaml.safe_load(file)

jobs = []
for n in range(1, args.count + 1):
    job = copy.deepcopy(example)
    due = now if args.urgent else now + timedelta(hours=1 + n % 12)
    kind = "urgent" if args.urgent else "manatees"
    job["metadata"]["name"] = f"{kind}-{now:%H%M%S}-{n}"
    job["metadata"]["annotations"] = {
        "greenwindow/deadline": due.isoformat(timespec="seconds"),
        "greenwindow/minutes": "5",
    }
    job["spec"]["template"]["spec"]["containers"][0]["command"][-1] = f"{n % 11 / 100}"
    jobs.append(job)
print(yaml.safe_dump_all(jobs, sort_keys=False))

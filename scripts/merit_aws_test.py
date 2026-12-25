"""Step 3: can a machine in AWS Mumbai read MERIT India?

Run:     python3 merit_aws_test.py [minutes]      (default 15, one request a minute)
Output:  merit_aws_log.csv, one row per try, failures included
"""
import csv, ipaddress, json, re, sys, time, urllib.request
from datetime import datetime, timezone

URL = "https://meritindia.in/Dashboard/BindAllIndiaMap"
FIELDS = ["demand", "thermal", "gas", "nuclear", "hydro",
          "renewable", "storage", "other", "transnational"]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "feasibility-test/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def where_am_i():
    """Look up our public IP in the list of address ranges that AWS publishes."""
    ip = ipaddress.ip_address(get("https://checkip.amazonaws.com").strip())
    ranges = json.loads(get("https://ip-ranges.amazonaws.com/ip-ranges.json"))["prefixes"]
    regions = {p["region"] for p in ranges if ip in ipaddress.ip_network(p["ip_prefix"])}
    return ", ".join(sorted(regions)) or "not an AWS address"


def read_merit():
    html = get(URL)
    nums = [int(n.replace(",", "")) for n in re.findall(r'class="counter">\s*([\d,]+)', html)]
    if len(nums) != len(FIELDS):
        raise ValueError(f"expected {len(FIELDS)} numbers, got {len(nums)}")
    if not 80_000 < nums[0] < 400_000:
        raise ValueError(f"demand looks wrong: {nums[0]} MW")
    return nums


def lambda_handler(event, context):
    """AWS Lambda calls this. One call = one try, and failures are returned, not raised."""
    result = {"time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        result["running_from"] = where_am_i()
    except Exception as e:
        result["running_from"] = f"could not tell: {e}"
    start = time.monotonic()
    try:
        result["merit"] = dict(zip(FIELDS, read_merit()))
        result["ok"] = True
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
        result["ok"] = False
    result["seconds"] = round(time.monotonic() - start, 2)
    return result


def main():
    tries = int(sys.argv[1]) if len(sys.argv) > 1 else 15
    try:
        print("Running from:", where_am_i())
    except Exception as e:
        print("Running from: could not tell:", e)
    good, changes, last, slowest = 0, 0, None, 0
    with open("merit_aws_log.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fetched_at_utc", "ok", "seconds", "error"] + FIELDS)
        for i in range(tries):
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            start = time.monotonic()
            nums, error = [], ""
            try:
                nums = read_merit()
            except Exception as e:
                error = f"{type(e).__name__}: {e}"
            took = time.monotonic() - start
            slowest = max(slowest, took)
            w.writerow([now, int(not error), round(took, 2), error] + nums)
            f.flush()
            if error:
                print(f"{i+1}/{tries}  FAILED  {took:.1f}s  {error}", flush=True)
            else:
                good += 1
                changes += last is not None and nums != last
                last = nums
                print(f"{i+1}/{tries}  ok  {took:.1f}s  demand={nums[0]:,}  renewable={nums[5]:,}", flush=True)
            if i + 1 < tries:
                time.sleep(max(0, 60 - took))
    print(f"\nRESULT: {good} of {tries} worked, {changes} changes seen, slowest {slowest:.1f}s")


if __name__ == "__main__":
    main()

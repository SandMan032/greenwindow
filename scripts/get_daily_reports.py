"""Download Grid-India's daily reports (the .xls files with 15-minute data).

Setup:  pip install xlrd
Run:    python3 scripts/get_daily_reports.py 2025-06-25              (from that day to now)
        python3 scripts/get_daily_reports.py 2026-12-17 2026-12-23   (a date range)

Files go to data/raw/psp/YYYY-MM-DD.xls, about 0.3 MB a day. Days already there are skipped.
Source: https://grid-india.in/en/reports/daily-psp-report
"""
import json
import re
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

LIST = "https://webapi.grid-india.in/api/v1/file"
FILES = "https://webcdn.grid-india.in/"
OUT = Path(__file__).resolve().parents[1] / "data/raw/psp"
PAUSE = 1.0     # seconds between downloads: be polite
AGENT = {"User-Agent": "GreenWindow student project"}


def get(url, body=None):
    head = dict(AGENT, **({"Content-Type": "application/json"} if body else {}))
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers=head)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def listing(year):
    """All .xls reports of one financial year, as {day: file path}."""
    fy = f"{year}-{(year + 1) % 100:02d}"
    reply = json.loads(get(LIST, {"_source": "GRDW", "_type": "DAILY_PSP_REPORT",
                                  "_fileDate": fy, "_month": "00"}))
    items = reply if isinstance(reply, list) else next(v for v in reply.values() if isinstance(v, list))
    days = {}
    for f in items:
        m = re.match(r"(\d\d)\.(\d\d)\.(\d\d)", f["Title_"])
        if m and f["FilePath"].lower().endswith((".xls", ".xlsx")):
            days[f"20{m[3]}-{m[2]}-{m[1]}"] = f["FilePath"]
    return days


def main():
    first = sys.argv[1] if len(sys.argv) > 1 else "2025-06-25"
    last = sys.argv[2] if len(sys.argv) > 2 else date.today().isoformat()
    days = {}
    for year in range(int(first[:4]) - 1, int(last[:4]) + 1):
        days.update(listing(year))
    OUT.mkdir(parents=True, exist_ok=True)
    todo = [d for d in sorted(days) if first <= d <= last and not (OUT / f"{d}.xls").exists()]
    print(f"{len(todo)} reports to download")
    failed = []
    for i, d in enumerate(todo, 1):
        try:
            (OUT / f"{d}.xls").write_bytes(get(FILES + days[d]))
        except Exception as e:
            failed.append(d)
            print(f"{d}: {e}")
        if i % 25 == 0:
            print(f"  {i} of {len(todo)}")
        time.sleep(PAUSE)
    print(f"Done. {len(failed)} failed{': ' + ', '.join(failed) if failed else ''}. Run again to retry.")


if __name__ == "__main__":
    main()

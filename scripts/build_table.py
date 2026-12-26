"""Build the clean hourly table from the official daily reports.

Setup:  pip install xlrd
Run:    PYTHONPATH=src python scripts/build_table.py

Reads data/raw/psp/*.xls and writes data/clean/hourly.csv. If that file already exists, its MERIT
hours are kept, and hours covered by a report are replaced by the official numbers.
"""

from pathlib import Path

from greenwindow.hourly import to_hours
from greenwindow.readers import read_report
from greenwindow.table import add_hours, from_csv, to_csv

DATA = Path(__file__).resolve().parents[1] / "data"
OUT = DATA / "clean/hourly.csv"

table = from_csv(OUT.read_text()) if OUT.exists() else {}
files = sorted((DATA / "raw/psp").glob("*.xls"))
readings = [reading for file in files for reading in read_report(file)]
table = add_hours(table, to_hours(readings), "report")

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(to_csv(table))
print(f"{len(files)} reports -> {len(table)} hours, saved to {OUT.relative_to(DATA.parent)}")

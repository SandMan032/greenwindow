"""Train a model on everything we have, and save it with a label.

Run:  PYTHONPATH=src python -m greenwindow.release v1
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import joblib

from greenwindow.evaluate import evaluate, load_rows
from greenwindow.features import INPUTS
from greenwindow.model import train

# How each version is made. v1 starts from yesterday. v2 also uses today's difference.
VERSIONS = {"v1": {"live_start": False}, "v2": {"live_start": True}}


def make_label(version, rows, scores):
    """What is in the file: which model, when it was trained, on what, and how good it is."""
    return {
        "version": version,
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "learned_until": rows["target"].max().isoformat(),
        "examples": len(rows),
        "inputs": INPUTS,
        "scores": scores,
    }


def save_model(model, label, folder):
    """Write model.joblib (the model) and model.json (its label)."""
    folder.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, folder / "model.joblib")
    (folder / "model.json").write_text(json.dumps(label, indent=2) + "\n")


def load_model(folder):
    """Read a model and its label. Refuse it if it expects other inputs than ours."""
    label = json.loads((Path(folder) / "model.json").read_text())
    if label["inputs"] != INPUTS:
        raise ValueError(f"{label['version']} was trained on different inputs")
    return joblib.load(Path(folder) / "model.joblib"), label


def main(version, path="data/clean/hourly.csv"):
    rows = load_rows(path)
    scores = evaluate(rows, **VERSIONS[version])
    if not scores["passed"]:
        sys.exit("Not saved: the model did not pass.")
    model = train(rows, **VERSIONS[version])
    folder = Path("models") / version
    save_model(model, make_label(version, rows, scores), folder)
    print(f"\nSaved to {folder}/")


if __name__ == "__main__":
    main(*sys.argv[1:])

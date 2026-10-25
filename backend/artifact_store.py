"""Read-only access to saved ML artifacts (CSV/JSON). Never writes, never trains."""

import csv
import json
import os
from pathlib import Path

ARTIFACTS_DIR = Path(
    os.environ.get("ARTIFACTS_DIR", Path(__file__).resolve().parent.parent / "artifacts")
)


class ArtifactMissing(Exception):
    def __init__(self, filename):
        super().__init__(f"Artifact not found: {filename}")
        self.filename = filename


def path(filename):
    return ARTIFACTS_DIR / filename


def exists(filename):
    return path(filename).is_file()


def read_json(filename):
    if not exists(filename):
        raise ArtifactMissing(filename)
    with open(path(filename), encoding="utf-8") as f:
        return json.load(f)


def read_csv(filename):
    """Return rows as dicts; numeric strings are converted to float/int."""
    if not exists(filename):
        raise ArtifactMissing(filename)
    with open(path(filename), encoding="utf-8", newline="") as f:
        return [{k: _num(v) for k, v in row.items()} for row in csv.DictReader(f)]


def read_two_level_summary(filename):
    """Parse a pandas `groupby().agg(['mean','std'])` CSV with a two-row header."""
    if not exists(filename):
        raise ArtifactMissing(filename)
    with open(path(filename), encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    metrics, stats = rows[0], rows[1]
    result = {}
    for row in rows[3:]:
        if not row or not row[0]:
            continue
        entry = {}
        for metric, stat, value in zip(metrics[1:], stats[1:], row[1:]):
            entry.setdefault(metric, {})[stat] = _num(value)
        result[row[0]] = entry
    return result


def _num(value):
    if value is None or value == "":
        return None
    try:
        f = float(value)
    except ValueError:
        return value
    return int(f) if f.is_integer() and "." not in value and "e" not in value.lower() else f

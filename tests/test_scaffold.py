"""Installation and fixture checks for Phase 0."""
import csv
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

import gpsrefine


def test_installed_package():
    assert gpsrefine.__doc__
    assert version("gpsrefine") == "0.1.0"


def test_synthetic_fixture_uses_canonical_point_schema():
    path = Path(__file__).parent / "fixtures" / "synthetic_points.csv"
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    assert len({row["point_id"] for row in rows}) == len(rows) == 2
    assert {row["vehicle_id"] for row in rows} == {"synthetic"}
    times = [datetime.fromisoformat(row["timestamp"]) for row in rows]
    assert all(time.utcoffset().total_seconds() == 0 for time in times)
    assert times == sorted(times)
    assert all(12 <= float(row["longitude"]) < 13 for row in rows)
    assert all(41 <= float(row["latitude"]) < 42 for row in rows)

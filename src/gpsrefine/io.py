"""Read CRAWDAD Rome Taxi observations while accounting for rejected rows."""

import math
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import islice
from pathlib import Path

import pandas as pd

POINT_TYPES = {
    "point_id": "string",
    "vehicle_id": "string",
    "timestamp": "datetime64[us, UTC]",
    "longitude": "float64",
    "latitude": "float64",
    "source_line": "int64",
}
AUDIT_TYPES = {
    "point_id": "string",
    "source_line": "int64",
    "action": "string",
    "reason": "string",
    "rule": "string",
}
POINT_ORDER = ["vehicle_id", "timestamp", "source_line", "point_id"]
_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_POINT = re.compile(rf"POINT\s*\(\s*({_NUMBER})\s+({_NUMBER})\s*\)", re.IGNORECASE)


@dataclass(frozen=True)
class Bounds:
    """Allowed region in degrees. This box does not cross the antimeridian."""

    south: float
    west: float
    north: float
    east: float

    def __post_init__(self) -> None:
        if not (-90 <= self.south < self.north <= 90 and -180 <= self.west < self.east <= 180):
            raise ValueError("Bounds require ordered, valid latitude and longitude limits")

    def contains(self, latitude: float, longitude: float) -> bool:
        return self.south <= latitude <= self.north and self.west <= longitude <= self.east


# An intentionally broad Rome-area sanity check, separate from the study extent.
ROME_BOUNDS = Bounds(south=41.0, west=11.0, north=43.0, east=14.0)


@dataclass(frozen=True)
class IngestionResult:
    points: pd.DataFrame
    audit: pd.DataFrame
    lines_read: int


def _frame(rows: list[tuple], types: dict[str, str]) -> pd.DataFrame:
    return pd.DataFrame({
        name: pd.array([row[index] for row in rows], dtype=dtype)
        for index, (name, dtype) in enumerate(types.items())
    })


def _parse_row(raw: bytes, line: int, bounds: Bounds | None) -> tuple | str:
    try:
        text = raw.decode("utf-8-sig" if line == 1 else "utf-8")
    except UnicodeDecodeError:
        return "invalid_encoding"

    fields = text.strip().split(";")
    if len(fields) != 3:
        return "invalid_field_count"
    vehicle_id, stamp, geometry = (field.strip() for field in fields)
    if not vehicle_id:
        return "missing_vehicle_id"

    try:
        timestamp = datetime.fromisoformat(stamp)
        if timestamp.utcoffset() is None:
            return "missing_timestamp_offset"
        timestamp = timestamp.astimezone(UTC)
    except (ValueError, OverflowError):
        return "invalid_timestamp"

    match = _POINT.fullmatch(geometry)
    if not match:
        return "invalid_point"
    latitude, longitude = map(float, match.groups())
    if not (math.isfinite(latitude) and math.isfinite(longitude)):
        return "invalid_coordinate_range"

    expected = bounds is None or bounds.contains(latitude, longitude)
    swapped = bounds is not None and bounds.contains(longitude, latitude)
    if swapped and not expected:
        return "suspected_swapped_axes"
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return "invalid_coordinate_range"
    if not expected:
        return "outside_bounds"
    return vehicle_id, timestamp, longitude, latitude


def _validate_size(value: int, *, name: str, minimum: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


def iter_rome_taxi(
    path: str | Path,
    *,
    chunk_size: int = 4096,
    max_rows: int | None = None,
    start_line: int = 1,
    bounds: Bounds | None = ROME_BOUNDS,
    source_id: str | None = None,
) -> Iterator[IngestionResult]:
    """Yield typed chunks of physical lines. Vehicles can cross chunk boundaries.

    Set bounds=None to use global coordinate ranges only. max_rows caps physical
    lines from start_line, including rejected ones. start_line and point IDs
    use the original one-based source line.
    """
    _validate_size(chunk_size, name="chunk_size", minimum=1)
    _validate_size(start_line, name="start_line", minimum=1)
    if max_rows is not None:
        _validate_size(max_rows, name="max_rows", minimum=0)
    path = Path(path)
    label = path.name if source_id is None else source_id
    if not label or not label.strip():
        raise ValueError("source_id must be nonempty")

    points = []
    audit = []
    with path.open("rb") as source:
        window = islice(source, start_line - 1, None)
        for line, raw in enumerate(islice(window, max_rows), start=start_line):
            point_id = f"{label}:{line}"
            parsed = _parse_row(raw, line, bounds)
            if isinstance(parsed, str):
                audit.append((point_id, line, "reject", parsed, "rome_taxi_input"))
            else:
                points.append((point_id, *parsed, line))
            if len(points) + len(audit) == chunk_size:
                yield IngestionResult(_frame(points, POINT_TYPES), _frame(audit, AUDIT_TYPES), chunk_size)
                points.clear()
                audit.clear()

    if points or audit:
        yield IngestionResult(_frame(points, POINT_TYPES), _frame(audit, AUDIT_TYPES), len(points) + len(audit))


def read_rome_taxi(
    path: str | Path,
    *,
    max_rows: int,
    start_line: int = 1,
    chunk_size: int = 4096,
    bounds: Bounds | None = ROME_BOUNDS,
    source_id: str | None = None,
) -> IngestionResult:
    """Materialize a bounded line window and sort its accepted observations together."""
    _validate_size(max_rows, name="max_rows", minimum=0)
    batches = list(iter_rome_taxi(
        path, chunk_size=chunk_size, max_rows=max_rows, start_line=start_line,
        bounds=bounds, source_id=source_id,
    ))
    if not batches:
        return IngestionResult(_frame([], POINT_TYPES), _frame([], AUDIT_TYPES), 0)

    points = pd.concat([batch.points for batch in batches], ignore_index=True)
    points = points.sort_values(POINT_ORDER, ignore_index=True)
    audit = pd.concat([batch.audit for batch in batches], ignore_index=True)
    return IngestionResult(points, audit, sum(batch.lines_read for batch in batches))

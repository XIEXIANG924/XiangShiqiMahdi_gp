"""Segment trajectories and record point-level cleaning decisions."""

import math
from dataclasses import dataclass
from typing import Literal

import pandas as pd

from .io import AUDIT_TYPES, POINT_ORDER, POINT_TYPES, _frame
from .trajectory import geodesic_distance_m

_CLEAN_AUDIT_TYPES = {**AUDIT_TYPES, "elapsed_s": "float64", "distance_m": "float64", "speed_m_s": "float64"}
_METRIC_TYPES = {
    "segment_id": "string",
    "segment_start_reason": "string",
    "elapsed_s": "float64",
    "distance_m": "float64",
    "speed_m_s": "float64",
    "is_flagged": "bool",
}
_NO_STEP = (math.nan, math.nan, math.nan)


@dataclass(frozen=True)
class CleaningConfig:
    """Provisional thresholds in seconds and metres per second."""

    max_gap_s: float = 120.0
    max_speed_m_s: float = 55.0
    speed_action: Literal["flag", "drop"] = "flag"

    def __post_init__(self) -> None:
        for name in ("max_gap_s", "max_speed_m_s"):
            value = getattr(self, name)
            if isinstance(value, bool) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be positive and finite")
        if self.speed_action not in ("flag", "drop"):
            raise ValueError("speed_action must be 'flag' or 'drop'")


@dataclass(frozen=True)
class CleaningResult:
    points: pd.DataFrame
    audit: pd.DataFrame


def _normalize_input(points: pd.DataFrame) -> pd.DataFrame:
    missing = set(POINT_TYPES).difference(points.columns)
    if missing:
        raise ValueError(f"Missing point columns: {', '.join(sorted(missing))}")
    if not points.columns.is_unique or set(_METRIC_TYPES).intersection(points.columns):
        raise ValueError("Expected unique, unsegmented point columns")
    for field in ("point_id", "vehicle_id"):
        if not all(isinstance(value, str) and value.strip() for value in points[field]):
            raise ValueError(f"{field} must contain nonempty strings")
    if points["point_id"].duplicated().any():
        raise ValueError("point_id must be unique")
    source_lines = points["source_line"]
    if (not pd.api.types.is_integer_dtype(source_lines.dtype)
            or source_lines.isna().any() or source_lines.lt(1).any()):
        raise ValueError("source_line must contain positive integers")
    for field, limit in (("longitude", 180), ("latitude", 90)):
        values = points[field]
        if (not pd.api.types.is_numeric_dtype(values.dtype)
                or pd.api.types.is_bool_dtype(values.dtype)
                or not values.between(-limit, limit).fillna(False).all()):
            raise ValueError(f"{field} must contain finite values in [-{limit}, {limit}]")
    timestamps = points["timestamp"]
    if not isinstance(timestamps.dtype, pd.DatetimeTZDtype) or timestamps.isna().any():
        raise ValueError("timestamp must contain timezone-aware datetimes")
    return points.assign(timestamp=timestamps.dt.tz_convert("UTC")).sort_values(POINT_ORDER, ignore_index=True)


def segment_and_clean(
    points: pd.DataFrame, config: CleaningConfig = CleaningConfig(),
) -> CleaningResult:
    """Return retained observations with segment and step metrics, plus an audit.

    Keep the first same-time record in source-line order for each vehicle.
    A gap or a flagged fast step starts a new segment. With speed_action='drop',
    compare subsequent observations against the last retained point.
    """
    ordered = _normalize_input(points)
    duplicates = ordered.duplicated(["vehicle_id", "timestamp"])
    retained_indices = []
    metrics = []
    audit = []
    previous = None
    segment_id = ""

    for index, row in enumerate(ordered.itertuples(index=False)):
        if duplicates.iat[index]:
            audit.append((row.point_id, row.source_line, "drop", "duplicate_timestamp", "keep_first_source_line", *_NO_STEP))
            continue

        reason = "vehicle_start"
        step = _NO_STEP
        flagged = False
        if previous is not None and previous.vehicle_id == row.vehicle_id:
            delta = row.timestamp - previous.timestamp
            elapsed = delta.total_seconds() + delta.nanoseconds * 1e-9
            if elapsed > config.max_gap_s:
                reason = "time_gap"
                audit.append((row.point_id, row.source_line, "split", reason, "max_gap_s", elapsed, math.nan, math.nan))
            else:
                distance = geodesic_distance_m(previous.longitude, previous.latitude, row.longitude, row.latitude)
                speed = distance / elapsed
                if speed > config.max_speed_m_s:
                    reason = "implausible_speed"
                    audit.append((
                        row.point_id, row.source_line, config.speed_action, reason,
                        "max_speed_m_s", elapsed, distance, speed,
                    ))
                    if config.speed_action == "drop":
                        continue
                    flagged = True
                else:
                    reason = None
                    step = (elapsed, distance, speed)

        if reason is not None:
            segment_id = f"seg:{row.point_id}"
        retained_indices.append(index)
        metrics.append((segment_id, reason, *step, flagged))
        previous = row

    retained = ordered.iloc[retained_indices].reset_index(drop=True)
    return CleaningResult(
        pd.concat([retained, _frame(metrics, _METRIC_TYPES)], axis=1),
        _frame(audit, _CLEAN_AUDIT_TYPES),
    )

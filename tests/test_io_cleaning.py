"""Synthetic tests for the Xiang Phase 1 I/O and cleaning contracts."""

import math

import pandas as pd
import pytest

from gpsrefine.cleaning import CleaningConfig, segment_and_clean
from gpsrefine.io import iter_rome_taxi, read_rome_taxi
from gpsrefine.trajectory import geodesic_distance_m


def write_trace(tmp_path, rows):
    path = tmp_path / "synthetic.txt"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


def test_read_normalizes_axes_offsets_and_stable_source_ids(tmp_path):
    path = write_trace(tmp_path, [
        "002;2014-02-01 01:00:02.123456+01;POINT(41.91 12.51)",
        "001;2014-02-01T00:00:00Z;POINT(41.90 12.50)",
        "002;2014-02-01 02:00:01+02:00;POINT(41.92 12.52)",
    ])
    report = read_rome_taxi(path, max_rows=3, chunk_size=1, source_id="demo")

    assert report.lines_read == 3 and report.audit.empty
    assert report.points["vehicle_id"].tolist() == ["001", "002", "002"]
    assert report.points["point_id"].tolist() == ["demo:2", "demo:3", "demo:1"]
    assert report.points["source_line"].tolist() == [2, 3, 1]
    assert report.points["longitude"].tolist() == [12.50, 12.52, 12.51]
    assert report.points["latitude"].tolist() == [41.90, 41.92, 41.91]
    assert report.points["timestamp"].astype(str).tolist()[-1].endswith("02.123456+00:00")
    assert str(report.points["timestamp"].dt.tz) == "UTC"


@pytest.mark.parametrize(("line", "reason"), [
    ("01;2014-02-01T00:00:00Z;POINT(12.5 41.9)", "suspected_swapped_axes"),
    ("01;2014-02-01T00:00:00Z;POINT(50 12.5)", "outside_bounds"),
    ("01;2014-02-01T00:00:00Z;POINT(95 12.5)", "invalid_coordinate_range"),
    ("01;2014-02-01T00:00:00Z;POINT(41.9 1e999)", "invalid_coordinate_range"),
    ("01;2014-02-01T00:00:00;POINT(41.9 12.5)", "missing_timestamp_offset"),
    ("01;2014-02-30T00:00:00Z;POINT(41.9 12.5)", "invalid_timestamp"),
    ("01;2014-02-01T00:00:00Z;POINT(41.9)", "invalid_point"),
    ("01;2014-02-01T00:00:00Z", "invalid_field_count"),
    (";2014-02-01T00:00:00Z;POINT(41.9 12.5)", "missing_vehicle_id"),
])
def test_bad_row_is_audited(tmp_path, line, reason):
    report = read_rome_taxi(write_trace(tmp_path, [line]), max_rows=1)

    assert report.points.empty
    assert report.lines_read == 1
    assert report.audit[["point_id", "source_line", "action", "reason"]].iloc[0].tolist() == [
        "synthetic.txt:1", 1, "reject", reason,
    ]


def test_chunk_and_total_limits_count_physical_lines(tmp_path):
    path = tmp_path / "synthetic.txt"
    good = b"01;2014-02-01T00:00:00Z;POINT(41.9 12.5)\n"
    path.write_bytes(good + b"\xff\n" + good + good + good)
    chunks = list(iter_rome_taxi(path, chunk_size=2, max_rows=3))

    assert [batch.lines_read for batch in chunks] == [2, 1]
    assert chunks[0].audit["reason"].tolist() == ["invalid_encoding"]
    assert [batch.points["source_line"].tolist() for batch in chunks] == [[1], [3]]
    assert read_rome_taxi(path, max_rows=0).points.empty


def test_unique_time_and_gaps_are_per_vehicle_and_never_treated_as_steps(tmp_path):
    path = write_trace(tmp_path, [
        "A;2014-02-01T00:02:06Z;POINT(41.9 12.5001)",
        "A;2014-02-01T00:00:05Z;POINT(41.9 12.5)",
        "B;2014-02-01T00:00:05Z;POINT(41.9 12.5)",
        "A;2014-02-01T00:00:00Z;POINT(41.9 12.5)",
        "A;2014-02-01T01:00:05+01:00;POINT(41.9 12.5002)",
    ])
    points = read_rome_taxi(path, max_rows=5, chunk_size=2, source_id="demo").points
    result = segment_and_clean(points)
    permuted = segment_and_clean(points.iloc[::-1].reset_index(drop=True))

    pd.testing.assert_frame_equal(result.points, permuted.points)
    pd.testing.assert_frame_equal(result.audit, permuted.audit)
    assert result.points["source_line"].tolist() == [4, 2, 1, 3]
    assert result.points["segment_id"].tolist() == ["seg:demo:4", "seg:demo:4", "seg:demo:1", "seg:demo:3"]
    assert result.points.loc[1, ["elapsed_s", "distance_m", "speed_m_s"]].tolist() == [5, 0, 0]
    assert result.points.loc[[0, 2, 3], "distance_m"].isna().all()
    assert result.audit[["action", "reason"]].values.tolist() == [
        ["drop", "duplicate_timestamp"], ["split", "time_gap"],
    ]


def test_flag_splits_at_implausible_speed_and_retains_observation(tmp_path):
    path = write_trace(tmp_path, [
        "A;2014-02-01T00:00:00Z;POINT(41.9 12.5)",
        "A;2014-02-01T00:00:05Z;POINT(41.9 12.55)",
        "A;2014-02-01T00:00:10Z;POINT(41.9 12.55)",
    ])
    result = segment_and_clean(read_rome_taxi(path, max_rows=3).points)

    assert len(result.points) == 3 and result.points["segment_id"].nunique() == 2
    assert result.points["is_flagged"].tolist() == [False, True, False]
    assert math.isnan(result.points.loc[1, "speed_m_s"])
    assert result.points.loc[2, "speed_m_s"] == 0
    assert result.audit.loc[0, "action"] == "flag"
    assert result.audit.loc[0, "speed_m_s"] > 55


def test_drop_compares_next_point_against_last_retained_and_preserves_turn(tmp_path):
    path = write_trace(tmp_path, [
        "A;2014-02-01T00:00:00Z;POINT(41.9000 12.5000)",
        "A;2014-02-01T00:00:05Z;POINT(41.9000 12.5500)",
        "A;2014-02-01T00:00:10Z;POINT(41.9000 12.5001)",
        "A;2014-02-01T00:00:15Z;POINT(41.9001 12.5001)",
    ])
    result = segment_and_clean(
        read_rome_taxi(path, max_rows=4).points, CleaningConfig(speed_action="drop"),
    )

    assert result.points["source_line"].tolist() == [1, 3, 4]
    assert result.points["segment_id"].nunique() == 1
    assert result.points["elapsed_s"].iloc[1:].tolist() == [10, 5]
    assert result.points["distance_m"].iloc[1:].tolist() == pytest.approx([8.30, 11.11], abs=0.1)
    assert result.audit.loc[0, "action"] == "drop"
    assert result.audit.loc[0, "reason"] == "implausible_speed"


def test_repeated_id_and_naive_time_are_invalid_for_cleaning(tmp_path):
    path = write_trace(tmp_path, ["A;2014-02-01T00:00:00Z;POINT(41.9 12.5)"])
    points = read_rome_taxi(path, max_rows=1).points

    with pytest.raises(ValueError, match="point_id must be unique"):
        segment_and_clean(pd.concat([points, points], ignore_index=True))
    with pytest.raises(ValueError, match="timezone-aware"):
        segment_and_clean(points.assign(timestamp=points["timestamp"].dt.tz_localize(None)))


def test_empty_input_preserves_output_schema(tmp_path):
    path = tmp_path / "empty.txt"
    path.touch()
    ingest = read_rome_taxi(path, max_rows=8)
    cleaned = segment_and_clean(ingest.points)

    assert ingest.lines_read == 0 and cleaned.points.empty and cleaned.audit.empty
    assert str(cleaned.points["timestamp"].dtype) == "datetime64[us, UTC]"
    assert str(cleaned.points["segment_id"].dtype) == "string"


def test_threshold_boundaries_are_inclusive(tmp_path):
    path = write_trace(tmp_path, [
        "A;2014-02-01T00:00:00Z;POINT(41.9 12.5)",
        "A;2014-02-01T00:02:00Z;POINT(41.9 12.5001)",
    ])
    points = read_rome_taxi(path, max_rows=2).points
    limit = geodesic_distance_m(12.5, 41.9, 12.5001, 41.9) / 120
    result = segment_and_clean(points, CleaningConfig(max_gap_s=120, max_speed_m_s=limit))

    assert result.audit.empty
    assert result.points["segment_id"].nunique() == 1
    assert result.points.loc[1, "speed_m_s"] == limit


def test_nanosecond_steps_do_not_look_like_duplicates(tmp_path):
    path = write_trace(tmp_path, [
        "A;2014-02-01T00:00:00Z;POINT(41.9 12.5)",
        "A;2014-02-01T00:00:01Z;POINT(41.9 12.5)",
    ])
    points = read_rome_taxi(path, max_rows=2).points.assign(
        timestamp=pd.to_datetime(["2014-02-01T00:00:00.000000000Z", "2014-02-01T00:00:00.000000001Z"], utc=True),
    )
    result = segment_and_clean(points)
    assert result.audit.empty
    assert result.points.loc[1, "elapsed_s"] == pytest.approx(1e-9)
    assert result.points.loc[1, "speed_m_s"] == 0

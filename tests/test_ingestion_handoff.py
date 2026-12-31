"""Check the offline trajectory table shared with downstream module owners."""

from pathlib import Path

import pandas as pd
import pytest

from gpsrefine.cleaning import segment_and_clean
from gpsrefine.io import iter_rome_taxi, read_rome_taxi

_FIXTURES = Path(__file__).parent / "fixtures" / "xiang"
_TRACE = _FIXTURES / "rome_taxi_example.txt"


@pytest.mark.parametrize("chunk_size", [1, 4, 20])
def test_synthetic_handoff_uses_same_segments_at_each_chunk_size(chunk_size):
    loaded = read_rome_taxi(_TRACE, max_rows=9, chunk_size=chunk_size, source_id="fixture")
    cleaned = segment_and_clean(loaded.points)
    expected = pd.read_csv(_FIXTURES / "expected_points.csv", dtype={
        "point_id": "string", "vehicle_id": "string", "segment_id": "string",
    })
    expected["timestamp"] = pd.to_datetime(expected["timestamp"], utc=True).astype("datetime64[us, UTC]")

    pd.testing.assert_frame_equal(cleaned.points[expected.columns], expected)
    assert loaded.lines_read == 9
    assert loaded.audit[["source_line", "reason"]].values.tolist() == [[9, "suspected_swapped_axes"]]
    assert cleaned.audit[["source_line", "action", "reason"]].values.tolist() == [
        [5, "drop", "duplicate_timestamp"],
        [6, "split", "time_gap"],
        [7, "flag", "implausible_speed"],
    ]
    first_step = cleaned.points.groupby("segment_id", sort=False).cumcount().eq(0)
    assert cleaned.points["distance_m"].isna().equals(first_step)
    # Geodesic calculations can leave tiny residual speeds across platforms.
    stop_speeds = cleaned.points.loc[cleaned.points["source_line"].isin([4, 8]), "speed_m_s"]
    assert stop_speeds.tolist() == pytest.approx([0, 0], abs=1e-9, rel=0)


def test_line_window_matches_full_source_ids_and_counts_rejected_rows():
    batches = list(iter_rome_taxi(_TRACE, start_line=7, max_rows=3, chunk_size=2, source_id="fixture"))
    assert [batch.lines_read for batch in batches] == [2, 1]
    assert batches[0].points["point_id"].tolist() == ["fixture:7", "fixture:8"]
    assert batches[1].audit["point_id"].tolist() == ["fixture:9"]

    window = read_rome_taxi(_TRACE, start_line=7, max_rows=3, source_id="fixture")
    full = read_rome_taxi(_TRACE, max_rows=20, source_id="fixture")
    pd.testing.assert_frame_equal(
        window.points,
        full.points.loc[full.points["source_line"].ge(7)].reset_index(drop=True),
    )
    assert window.lines_read == 3
    assert read_rome_taxi(_TRACE, max_rows=5, start_line=10).lines_read == 0
    assert read_rome_taxi(_TRACE, max_rows=0, start_line=3).lines_read == 0
    with pytest.raises(ValueError, match="start_line"):
        read_rome_taxi(_TRACE, max_rows=3, start_line=0)

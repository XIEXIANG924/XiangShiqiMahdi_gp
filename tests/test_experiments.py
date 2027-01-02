"""Offline experiment checks. Run with python -m pytest -q tests/test_experiments.py."""

import pandas as pd
import pytest

from gpsrefine.candidates import build_candidates
from experiments.compare import compare, contiguous_sample, continuous_segment, fixed_ids
from experiments.synthetic import experiment, fixture


def test_reentry_does_not_create_a_transition_or_erase_original_breaks():
    cleaned = pd.DataFrame({"point_id": list("abcdefg"), "segment_id": list("aaaaabb")})
    sample = contiguous_sample(cleaned, set("abdefg"))
    assert sample.point_id.tolist() == list("abdefg")
    assert sample.groupby("segment_id", sort=False).size().tolist() == [2, 2, 2]
    assert cleaned.segment_id.tolist() == list("aaaaabb")
    with pytest.raises(ValueError, match="No retained"):
        contiguous_sample(cleaned, set())


def test_fixed_sample_filters_then_sorts_and_caps_per_vehicle():
    rows = []
    for vehicle in range(22):
        for t in range(301 if vehicle == 1 else 20):
            rows.append((f"{vehicle}:{t}", f"v{vehicle:02}", t, len(rows) + 1,
                         12.60 if vehicle == 0 and t == 0 else 12.5, 41.9))
    raw = pd.DataFrame(rows[::-1], columns=["point_id", "vehicle_id", "timestamp",
                                          "source_line", "longitude", "latitude"])
    ids = fixed_ids(raw)
    assert len(ids) == 300 + 19 * 20
    assert {"1:0", "1:299", "20:19"} <= ids
    assert ids.isdisjoint({"1:300", "0:1", "21:0"})


def test_paired_metrics_after_omitting_an_observation():
    points, graph, _ = fixture()
    chosen = set(points.iloc[[0, 1, 3, 4, 20]].point_id)
    sample = contiguous_sample(points, chosen)
    report = compare(sample, graph, build_candidates(sample, graph))
    for key in ("nearest", "hmm"):
        assert report[key]["eligible"] == 5
        assert report[key]["segments"] == 3
        assert report[key]["continuity"]["denominator"] == 2
        assert report["common_residual_m"][key] == report[key]["residual_m"]


def test_invented_reference_experiment_is_reproducible():
    summary = experiment()
    assert summary == experiment()
    scores = summary["position_error"]
    assert {s["n"] for s in scores.values()} == {400}
    assert scores["hmm"]["rmse_m"] == pytest.approx(7.890229, abs=1e-5)
    assert scores["hmm"]["rmse_m"] < scores["nearest"]["rmse_m"]


def test_continuous_sample_excludes_excursions_then_breaks_length_ties_by_id():
    # The longest track has one point outside. It must not be clipped into a new trip.
    segments = ["z"] * 301 + ["x"] * 303 + ["a"] * 301 + ["b"] * 19
    frame = pd.DataFrame({"segment_id": segments, "longitude": 12.50, "latitude": 41.9})
    frame.loc[400, "longitude"] = 12.54
    chosen, eligible = continuous_segment(frame)
    assert eligible == 2
    assert chosen.index.tolist() == list(range(604, 904))
    with pytest.raises(ValueError, match="No complete"):
        continuous_segment(frame.tail(19))

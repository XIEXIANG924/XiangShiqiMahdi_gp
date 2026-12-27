"""Baseline: match every GPS point to the nearest road."""

import pandas as pd


class MatchResult:
    """One row per point, and one status per segment."""

    def __init__(self, points, segments):
        self.points = points
        self.segments = segments


def nearest_road(points, result):
    """
    Match each point to its rank 1 candidate.

    points: DataFrame with point_id and segment_id
    result: CandidateResult of the same points
    On a two-way road the smaller edge_id is used, so the direction is not reliable.
    """
    for col in ["point_id", "segment_id"]:
        if col not in points.columns or points[col].isna().any():
            raise ValueError(f"{col} must be present for every point")
    if points["point_id"].duplicated().any():
        raise ValueError("point_id must be unique")

    best = {}
    for i, row in result.candidates.iterrows():
        if row["rank"] == 1:
            best[row["point_id"]] = row

    reasons = {}
    for i, row in result.points.iterrows():
        reasons[row["point_id"]] = row["reason"]

    rows = []
    total = {}    # points in each segment
    matched = {}  # matched points in each segment
    for pid, seg in zip(points["point_id"], points["segment_id"]):
        if pid not in reasons:
            raise ValueError(f"Point {pid} was not included in the candidate search")
        if seg not in total:
            total[seg] = 0
            matched[seg] = 0
        total[seg] += 1

        if pid in best:
            road = best[pid]
            matched[seg] += 1
            rows.append((pid, seg, road["edge_id"], road["projected_x"], road["projected_y"],
                         road["distance_m"], road["offset_m"], "matched", None))
        else:
            rows.append((pid, seg, None, None, None, None, None, "unmatched", reasons[pid]))

    segments = []
    for seg in total:
        if matched[seg] == total[seg]:
            segments.append((seg, "matched"))
        elif matched[seg] == 0:
            segments.append((seg, "unmatched"))
        else:
            segments.append((seg, "partial"))

    rows = pd.DataFrame(rows, columns=[
        "point_id", "segment_id", "edge_id", "projected_x", "projected_y",
        "distance_m", "offset_m", "status", "reason"])
    segments = pd.DataFrame(segments, columns=["segment_id", "status"])
    return MatchResult(rows, segments)

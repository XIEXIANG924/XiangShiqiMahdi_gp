"""Evaluate the two GPSRefine matchers against the same eligible observations."""

from collections import Counter
from math import isfinite

import networkx as nx
import pandas as pd

from .baseline import MatchResult
from .hmm import Router, _segments


def _rate(numerator: int, denominator: int) -> dict:
    return {"numerator": numerator, "denominator": denominator,
            "rate": numerator / denominator if denominator else None}


def _residuals(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "mean": None, "median": None, "p95": None}
    s = pd.Series(values, dtype=float)
    return {"n": len(s), "mean": float(s.mean()), "median": float(s.median()),
            "p95": float(s.quantile(.95))}


def _aligned(points: pd.DataFrame, result: MatchResult) -> pd.DataFrame:
    rows = result.points
    if not set(("point_id", "segment_id", "status", "reason", "edge_id",
                "distance_m", "offset_m")).issubset(rows.columns):
        raise ValueError("Missing match fields")
    if (rows.point_id.duplicated().any() or points.point_id.duplicated().any()
            or set(rows.point_id) != set(points.point_id)):
        raise ValueError("Expected one result per eligible point_id")
    rows = rows.set_index("point_id").loc[points.point_id]
    if rows.segment_id.tolist() != points.segment_id.tolist():
        raise ValueError("Segment assignments differ from the input")
    if not rows.status.isin(["matched", "unmatched"]).all():
        raise ValueError("Unexpected point status")
    return rows


def evaluate(points: pd.DataFrame, result: MatchResult, graph: nx.MultiDiGraph, *,
             max_route_m: float = 1000.0, elapsed_s: float | None = None) -> dict:
    """Summarize one matcher on a complete ordered population.

    Supply the same graph and route cap used for decoding. Pass matcher-only
    seconds, excluding preprocessing and evaluation. The continuity denominator
    includes all within-segment adjacent pairs with two matches, even restarts.
    Missing endpoints are counted separately. Empty rates are None.
    Raises ValueError for inconsistent identities, measures or statuses.
    """
    if elapsed_s is not None and (not isfinite(elapsed_s) or elapsed_s < 0):
        raise ValueError("Invalid elapsed_s")
    router = Router(graph, max_route_m)
    rows = _aligned(points, result)
    segments = result.segments
    if (segments.segment_id.duplicated().any()
            or set(segments.segment_id) != set(points.segment_id)
            or not segments.status.isin(["matched", "partial", "too_short", "unmatched"]).all()):
        raise ValueError("Expected a valid status per segment")
    lookup = {r.Index: r for r in rows.itertuples()}
    residuals = []
    steps = Counter()
    broken_segments = 0
    for _, group in _segments(points):
        prev = None
        broken = False
        for pid in group.point_id:
            row = lookup[pid]
            matched = row.status == "matched"
            if matched:
                router.offset(row.edge_id, row.offset_m)
                if pd.isna(row.distance_m) or not isfinite(row.distance_m) or row.distance_m < 0:
                    raise ValueError("Invalid matched distance_m")
                residuals.append(float(row.distance_m))
            if prev is not None:
                if not matched or prev.status != "matched":
                    outcome = "missing_endpoint"
                else:
                    _, failure = router.route(prev.edge_id, prev.offset_m, row.edge_id, row.offset_m)
                    restarted = str(row.reason).startswith("restart_")
                    outcome = failure or ("restart" if restarted else "connected")
                steps[outcome] += 1
                broken |= outcome != "connected"
            prev = row
        broken_segments += int(broken)
    total = len(points)
    adjacent = sum(steps.values())
    attempted = adjacent - steps["missing_endpoint"]
    return {
        "eligible": total, "matched": len(residuals), "unmatched": total - len(residuals),
        "coverage": _rate(len(residuals), total),
        "segments": len(segments), "segment_status": dict(Counter(segments.status)),
        "segments_with_failed_or_missing_steps": broken_segments,
        "reasons": dict(Counter(rows.reason.dropna())),
        "residual_m": _residuals(residuals),
        "within_segment_pairs": adjacent, "excluded_pairs": steps["missing_endpoint"],
        "no_path": steps["no_path"], "route_limit": steps["route_limit"],
        "other_restarts": steps["restart"],
        "continuity": _rate(steps["connected"], attempted),
        "connected_over_all_pairs": _rate(steps["connected"], adjacent),
        "elapsed_s": elapsed_s, "points_per_s": total / elapsed_s if elapsed_s else None,
    }


def common_residuals(points: pd.DataFrame, baseline: MatchResult, hmm: MatchResult) -> dict:
    """Compare snap residuals in metres only where both methods matched."""
    a, b = _aligned(points, baseline), _aligned(points, hmm)
    shared = (a.status == "matched") & (b.status == "matched")
    return {name: _residuals(rows.loc[shared, "distance_m"].tolist())
            for name, rows in (("nearest", a), ("hmm", b))}

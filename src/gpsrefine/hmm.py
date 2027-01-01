"""Log-space map matching on directed roads, with explicit breaks in the path."""

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from math import isfinite, log
from numbers import Real

import networkx as nx
import pandas as pd

from .baseline import MatchResult
from .candidates import CandidateResult, check_points, emission_score
from .roads import NETWORK_CRS, check_crs
from .trajectory import geodesic_distance_m

_MATCH_COLUMNS = [
    "point_id", "segment_id", "edge_id", "projected_x", "projected_y",
    "distance_m", "offset_m", "status", "reason",
]


def _positive(name: str, value: float) -> None:
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")


@dataclass(frozen=True)
class HMMConfig:
    """Scales in metres. Defaults are illustrative, not fitted to Rome."""

    sigma_m: float = 10.0
    beta_m: float = 20.0
    max_route_m: float = 1000.0

    def __post_init__(self):
        for name in ("sigma_m", "beta_m", "max_route_m"):
            _positive(name, getattr(self, name))


class Router:
    """Bounded directed distances for one unchanged, prepared metric graph.

    A route returns (metres, None) or (None, failure reason). Cache up to
    128 local shortest-path trees. Only on a miss, use the graph of strongly
    connected components to distinguish no directed path from a long path.
    """

    def __init__(self, graph: nx.MultiDiGraph, max_route_m: float = 1000.0):
        _positive("max_route_m", max_route_m)
        if not isinstance(graph, nx.MultiDiGraph):
            raise ValueError("Expected a directed MultiDiGraph")
        check_crs(graph)
        self.limit = max_route_m
        self.lengths = {}
        for u, v, key, data in graph.edges(keys=True, data=True):
            length = data.get("length_m")
            if not isinstance(length, Real) or not isfinite(length) or length < 0:
                raise ValueError("Every edge needs a finite nonnegative length_m")
            self.lengths[u, v, key] = length

        @lru_cache(maxsize=128)
        def distances(source):
            return nx.single_source_dijkstra_path_length(
                graph, source, cutoff=max_route_m, weight="length_m"
            )

        @lru_cache(maxsize=1)
        def components():
            return nx.condensation(graph)

        @lru_cache(maxsize=128)
        def reachable_from(component):
            return nx.descendants(components(), component)

        def reachable(source, target):
            ids = components().graph["mapping"]
            return ids[source] == ids[target] or ids[target] in reachable_from(ids[source])

        self._distances = distances
        self._reachable = reachable

    def offset(self, edge: tuple, value: float) -> float:
        """Validate a directed offset and clip sub-micrometre roundoff."""
        if not isinstance(edge, tuple) or edge not in self.lengths:
            raise ValueError(f"Unknown directed edge_id {edge!r}")
        length = self.lengths[edge]
        if not isinstance(value, Real) or not -1e-6 <= value <= length + 1e-6:
            raise ValueError("offset_m must be finite and on the edge")
        return min(length, max(0.0, value))

    def route(self, start: tuple, a: float, end: tuple, b: float) -> tuple[float | None, str | None]:
        """Route between offsets a and b on keyed edges start and end, in metres."""
        a, b = self.offset(start, a), self.offset(end, b)
        if start == end and b >= a:
            distance = b - a
        else:
            # Even on the same road, going backwards requires a legal return.
            source, target = start[1], end[0]
            middle = 0.0 if source == target else self._distances(source).get(target)
            if middle is None:
                return None, "route_limit" if self._reachable(source, target) else "no_path"
            distance = self.lengths[start] - a + middle + b
        if distance > self.limit:
            return None, "route_limit"
        return distance, None


def _segments(points: pd.DataFrame):
    """Use the supplied chronological order, never crossing a vehicle boundary."""
    for name in ("point_id", "segment_id"):
        if name not in points or points[name].isna().any():
            raise ValueError(f"{name} must be present for every point")
    if points.point_id.duplicated().any():
        raise ValueError("point_id must be unique")
    for sid, group in points.groupby("segment_id", sort=False, observed=True):
        if "vehicle_id" in group and (group.vehicle_id.isna().any() or group.vehicle_id.nunique() != 1):
            raise ValueError("Expected one vehicle_id per segment")
        if "timestamp" in group:
            times = group.timestamp
            if times.isna().any() or times.duplicated().any() or not times.is_monotonic_increasing:
                raise ValueError("Expected strictly increasing timestamps per segment")
        yield sid, group


def _candidate_lists(points, candidates, graph, router):
    """Build rank-ordered options, distinguishing absent searches from empty ones."""
    check_points(points)
    if points[["longitude", "latitude"]].isna().any().any():
        raise ValueError("Missing GPS coordinates")
    if candidates.metadata.get("crs") != NETWORK_CRS:
        raise ValueError("Candidate CRS does not match the network")
    for key in ("snapshot", "source"):
        if candidates.metadata.get(key) != graph.graph.get(key):
            raise ValueError(f"Candidate {key} does not match the network")
    status = candidates.points
    table = candidates.candidates
    if not {"point_id", "status", "reason"}.issubset(status.columns):
        raise ValueError("Missing candidate search status columns")
    required = {"point_id", "rank", "edge_id", "distance_m", "offset_m", "projected_x", "projected_y"}
    if not required.issubset(table.columns):
        raise ValueError("Missing candidate columns")
    if status.point_id.duplicated().any():
        raise ValueError("Duplicate candidate search records")
    records = {r.point_id: r for r in status.itertuples(index=False)}
    requested = set(points.point_id)
    options = defaultdict(list)
    for row in table.itertuples(index=False):
        if row.point_id not in requested:
            continue  # A single segment can use a full batch's candidate table.
        router.offset(row.edge_id, row.offset_m)
        if not all(isinstance(v, Real) and isfinite(v) for v in
                   (row.distance_m, row.projected_x, row.projected_y)) or row.distance_m < 0:
            raise ValueError("Invalid candidate position or distance_m")
        options[row.point_id].append(row)
    for pid in requested:
        if pid not in records:
            raise ValueError(f"Point {pid} was not included in the candidate search")
        rows = options[pid]
        if records[pid].status != ("ok" if rows else "no_candidate"):
            raise ValueError("Inconsistent candidate search status")
        rows.sort(key=lambda r: r.rank)
        if [r.rank for r in rows] != list(range(1, len(rows) + 1)):
            raise ValueError("Expected unique consecutive candidate ranks from 1")
    return options, records


def _advance(previous, scores, current, observed, router, config):
    """Best feasible predecessor per state. Rank order resolves exact ties."""
    parents, totals = {}, {}
    limited = False
    for j, dest in enumerate(current):
        best = -float("inf")
        for i, score in scores.items():
            src = previous[i]
            route, failure = router.route(src.edge_id, src.offset_m, dest.edge_id, dest.offset_m)
            if failure:
                limited |= failure == "route_limit"
                continue
            transition = -abs(route - observed) / config.beta_m - log(config.beta_m)
            value = score + transition
            if not isfinite(value):
                raise ValueError("Non-finite transition score, check beta_m")
            if value > best:
                best = value
                parents[j] = i
        if j in parents:
            totals[j] = best
    return parents, totals, limited


def _backtrack(block, scores, chosen):
    """Trace the best final state back through one uninterrupted block."""
    if not block:
        return
    state = max(scores, key=scores.get)
    for pid, rows, parents in reversed(block):
        chosen[pid] = rows[state]
        state = parents.get(state)


def _decode(group, options, router, config):
    chosen, restarts = {}, {}
    block, scores = [], {}
    previous = None
    for point in group.itertuples(index=False):
        pid = point.point_id
        rows = options[pid]
        if not rows:
            _backtrack(block, scores, chosen)
            block, scores = [], {}
            continue

        parents, incoming = {}, {}
        if block:
            observed = geodesic_distance_m(previous.longitude, previous.latitude,
                                             point.longitude, point.latitude)
            parents, incoming, limited = _advance(
                block[-1][1], scores, rows, observed, router, config
            )
            if not incoming:
                _backtrack(block, scores, chosen)
                block = []
                restarts[pid] = "restart_route_limit" if limited else "restart_no_path"

        # Equal initial weights. A dead state stays dead until the entire block ends.
        scores = {}
        for j, row in enumerate(rows):
            if not block or j in incoming:
                total = incoming.get(j, 0.0) + emission_score(row.distance_m, config.sigma_m)
                if not isfinite(total):
                    raise ValueError("Non-finite score, check sigma_m and distances")
                scores[j] = total
        block.append((pid, rows, parents))
        previous = point
    _backtrack(block, scores, chosen)
    return chosen, restarts


def match_hmm(segment: pd.DataFrame, candidates: CandidateResult, graph: nx.MultiDiGraph,
              config: HMMConfig = HMMConfig()) -> MatchResult:
    """Decode one or more ordered cleaned segments with shared candidates.

    Supply WGS84 observations, build_candidates output and the same prepared
    EPSG:32633 graph. Return baseline-compatible points in input order and
    one status per segment. An isolated match is 'too_short' for transitions.
    Empty searches leave gaps. If every reachable prefix fails, finish that
    block and flag the first new match with a restart reason. Any break makes
    the segment partial. Invalid inputs raise ValueError.
    """
    router = Router(graph, config.max_route_m)
    options, records = _candidate_lists(segment, candidates, graph, router)
    output, segments = {}, []
    for sid, group in _segments(segment):
        chosen, restarts = _decode(group, options, router, config)
        for pid in group.point_id:
            if pid in chosen:
                r = chosen[pid]
                output[pid] = (pid, sid, r.edge_id, r.projected_x, r.projected_y,
                               r.distance_m, r.offset_m, "matched", restarts.get(pid))
            else:
                output[pid] = (pid, sid, None, None, None, None, None, "unmatched",
                               records[pid].reason)
        if not chosen:
            status = "unmatched"
        elif restarts or len(chosen) != len(group):
            status = "partial"
        else:
            status = "too_short" if len(group) == 1 else "matched"
        segments.append((sid, status))
    return MatchResult(
        pd.DataFrame([output[pid] for pid in segment.point_id], columns=_MATCH_COLUMNS),
        pd.DataFrame(segments, columns=["segment_id", "status"]),
    )

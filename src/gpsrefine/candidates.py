"""Find the candidate roads near each GPS point."""

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import box

from .roads import NETWORK_CRS, get_edges


class CandidateConfig:
    """Search radius in metres and maximum number of candidates per point."""

    def __init__(self, search_radius_m=50.0, top_k=8):
        if not 0 < search_radius_m < float("inf"):
            raise ValueError("search_radius_m must be positive and finite")
        if not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be an integer >= 1")
        self.search_radius_m = search_radius_m
        self.top_k = top_k


class CandidateResult:
    """Candidates table, status of every point, and network information."""

    def __init__(self, candidates, points, metadata):
        self.candidates = candidates
        self.points = points
        self.metadata = metadata


def project_point(point, start, end):
    """
    Find the closest position to a point on the segment start-end.

    Returns t: 0 is the start, 1 is the end.
    """
    x, y = point
    x1, y1 = start
    x2, y2 = end
    if start == end:
        return 0

    t = ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / ((x2 - x1) ** 2 + (y2 - y1) ** 2)

    # the closest position cannot be outside the segment
    if t < 0:
        return 0
    if t > 1:
        return 1
    return t


def snap_point(point, coords):
    """
    Find the closest position to a point on a road made of many segments.

    Returns distance, x, y and offset (metres from the start of the road).
    """
    px, py = point
    best_dist = float("inf")
    best_x = None
    best_y = None
    best_offset = None
    walked = 0.0

    for i in range(len(coords) - 1):
        x1, y1 = coords[i]
        x2, y2 = coords[i + 1]
        length = np.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)

        t = project_point(point, coords[i], coords[i + 1])
        x = x1 + t * (x2 - x1)
        y = y1 + t * (y2 - y1)
        dist = np.sqrt((px - x) ** 2 + (py - y) ** 2)

        if dist < best_dist:
            best_dist = dist
            best_x = x
            best_y = y
            best_offset = walked + t * length
        walked = walked + length

    return best_dist, best_x, best_y, best_offset


def emission_score(dist, sigma=10.0):
    """Log of the normal distribution: closer roads get a higher score."""
    if not 0 < sigma < float("inf"):
        raise ValueError("sigma must be positive and finite")
    return -0.5 * (dist / sigma) ** 2 - np.log(sigma * np.sqrt(2 * np.pi))


def check_points(points):
    for col in ["point_id", "longitude", "latitude"]:
        if col not in points.columns:
            raise ValueError(f"Missing point column: {col}")
    if points["point_id"].isna().any() or points["point_id"].duplicated().any():
        raise ValueError("point_id must be present and unique")
    if not points["longitude"].between(-180, 180).all():
        raise ValueError("longitude must be in WGS84 degrees")
    if not points["latitude"].between(-90, 90).all():
        raise ValueError("latitude must be in WGS84 degrees")


def build_candidates(points, graph, config=None):
    """
    Find and rank the roads near each GPS point.

    points: DataFrame with point_id, longitude, latitude
    graph: network from prepare_network
    Returns a CandidateResult.
    """
    if config is None:
        config = CandidateConfig()
    r = config.search_radius_m

    check_points(points)
    edges = get_edges(graph)
    west, south, east, north = edges.total_bounds

    # degrees -> metres
    geom = gpd.points_from_xy(points["longitude"], points["latitude"], crs="EPSG:4326")
    geom = geom.to_crs(NETWORK_CRS)

    rows = []
    status = []
    for pid, x, y in zip(points["point_id"], geom.x, geom.y):

        # the spatial index gives the roads around the point, then we check the real distance
        nearby = edges.sindex.query(box(x - r, y - r, x + r, y + r))
        found = []
        for i in nearby:
            edge_id = edges["edge_id"].iloc[i]
            line = edges.geometry.iloc[i]
            dist, sx, sy, offset = snap_point((x, y), line.coords)
            if dist <= r:
                # round so the two directions of a road have the same distance
                found.append((round(dist, 6), edge_id, sx, sy, offset))

        # sorted by distance, then by edge_id
        found.sort()
        rank = 1
        for dist, edge_id, sx, sy, offset in found[:config.top_k]:
            rows.append((pid, edge_id, sx, sy, dist, rank, offset))
            rank = rank + 1

        if len(found) > 0:
            status.append((pid, "ok", None))
        elif west <= x <= east and south <= y <= north:
            status.append((pid, "no_candidate", "no_road_within_radius"))
        else:
            status.append((pid, "no_candidate", "outside_network_extent"))

    candidates = pd.DataFrame(rows, columns=[
        "point_id", "edge_id", "projected_x", "projected_y", "distance_m", "rank", "offset_m"])
    status = pd.DataFrame(status, columns=["point_id", "status", "reason"])
    metadata = {
        "crs": NETWORK_CRS,
        "source": graph.graph["source"],
        "snapshot": graph.graph["snapshot"],
        "search_radius_m": r,
        "top_k": config.top_k,
    }
    return CandidateResult(candidates, status, metadata)

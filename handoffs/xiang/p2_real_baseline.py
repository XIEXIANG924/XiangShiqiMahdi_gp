"""Run a bounded real Rome Taxi integration experiment and emit safe aggregates."""

import argparse
import hashlib
import json
import os
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import osmnx as ox

from gpsrefine.baseline import nearest_road
from gpsrefine.candidates import CandidateConfig, build_candidates
from gpsrefine.cleaning import CleaningConfig, segment_and_clean
from gpsrefine.io import Bounds, read_rome_taxi
from gpsrefine.roads import download_network, load_network


def counts(values):
    return {str(key): int(value) for key, value in values.value_counts().items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=os.environ.get("GPSREFINE_DATA_DIR"))
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.data_dir is None:
        parser.error("Set GPSREFINE_DATA_DIR or pass --data-dir")
    args.cache_dir.mkdir(parents=True, exist_ok=True)
    ox.settings.cache_folder = str(args.cache_dir / "overpass")
    ox.settings.requests_timeout = 180
    snapshot = "2014-02-28T23:59:59Z"
    bounds = Bounds(south=41.87, west=12.44, north=41.94, east=12.54)
    graph_path = args.cache_dir / "rome-central-20140228.graphml"

    ingested = read_rome_taxi(args.data_dir / "taxi_february.txt", max_rows=50_000)
    cleaned = segment_and_clean(ingested.points, CleaningConfig())
    points = cleaned.points
    inside = points.longitude.between(12.45, 12.53) & points.latitude.between(41.88, 41.93)
    eligible = points.groupby("segment_id", sort=True).size()
    wholly_inside = inside.groupby(points.segment_id).all()
    eligible = eligible[wholly_inside & (eligible >= 20)]
    if eligible.empty:
        raise ValueError("No segment with at least 20 points wholly inside the fixed inner box")
    # Stable tie break is the segment ID order from groupby.
    selected_id = eligible.sort_values(ascending=False, kind="stable").index[0]
    selected = points.loc[points.segment_id.eq(selected_id)].head(300).copy()
    assert ingested.lines_read == len(ingested.points) + len(ingested.audit)
    assert len(ingested.points) == len(points) + cleaned.audit.action.eq("drop").sum()
    print(f"Selected {len(selected)} points from {len(eligible)} eligible segments", flush=True)

    if not graph_path.exists():
        print("Downloading historical OSM drive roads", flush=True)
        download_network(bounds, graph_path, snapshot)
    graph = load_network(graph_path)
    assert graph.graph["snapshot"] == snapshot
    start = perf_counter()
    candidates = build_candidates(selected, graph, CandidateConfig(50.0, 8))
    matched = nearest_road(selected, candidates)
    seconds = perf_counter() - start
    assert matched.points.point_id.tolist() == selected.point_id.tolist()
    assert len(matched.points) == len(selected)
    assert candidates.candidates.groupby("point_id").size().le(8).all()
    distances = matched.points.loc[matched.points.status.eq("matched"), "distance_m"].astype(float)
    assert distances.between(0, 50).all()
    assert matched.points.loc[matched.points.status.eq("unmatched"), "reason"].notna().all()
    summary = {
        "source": "CRAWDAD roma/taxi, DOI 10.15783/C7QC7M",
        "window": {"start_line": 1, "max_rows": 50000, "lines_read": ingested.lines_read,
                   "parsed": len(ingested.points), "rejected": len(ingested.audit),
                   "retained": len(points), "vehicles": int(points.vehicle_id.nunique()),
                   "segments": int(points.segment_id.nunique()),
                   "cleaning_audit": counts(cleaned.audit.action + "/" + cleaned.audit.reason)},
        "selection": {"rule": "Longest cleaned segment with at least 20 points wholly inside inner box, stable segment-ID tie break, first 300 observations",
                      "inner_box_wsen": [12.45, 41.88, 12.53, 41.93],
                      "eligible_segments": len(eligible), "points": len(selected),
                      "duration_s": (selected.timestamp.max() - selected.timestamp.min()).total_seconds(),
                      "flagged_points": int(selected.is_flagged.sum())},
        "cleaning_config": {"max_gap_s": 120, "max_speed_m_s": 55, "speed_action": "flag"},
        "roads": {"source": "OpenStreetMap contributors, ODbL", "snapshot": snapshot,
                  "bbox_wsen": [12.44, 41.87, 12.54, 41.94], "network_type": "drive",
                  "crs": "EPSG:32633", "nodes": graph.number_of_nodes(), "directed_edges": graph.number_of_edges(),
                  "graphml_sha256": hashlib.sha256(graph_path.read_bytes()).hexdigest()},
        "candidate_config": {"search_radius_m": 50, "top_k": 8},
        "results": {"candidate_rows": len(candidates.candidates), "point_status": counts(matched.points.status),
                    "unmatched_reasons": counts(matched.points.reason.dropna()),
                    "segment_status": counts(matched.segments.status),
                    "matched_fraction": len(distances) / len(selected),
                    "distance_m": {"mean": float(distances.mean()), "median": float(distances.median()),
                                   "p95": float(distances.quantile(.95)), "max": float(distances.max())},
                    "candidate_and_match_seconds": round(seconds, 3)},
        "versions": {name: version(name) for name in ["osmnx", "geopandas", "networkx", "shapely", "pandas", "numpy", "pyproj"]},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

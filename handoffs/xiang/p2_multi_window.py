"""Compare cleaning configurations on fixed real-data populations and roads."""

import argparse
import hashlib
import json
import os
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

from gpsrefine.baseline import nearest_road
from gpsrefine.candidates import CandidateConfig, build_candidates
from gpsrefine.cleaning import CleaningConfig, segment_and_clean
from gpsrefine.io import read_rome_taxi
from gpsrefine.roads import load_network
from p2_real_baseline import counts


def distance_summary(values):
    if values.empty:
        return {key: None for key in ("mean", "median", "p95", "max")}
    return {"mean": float(values.mean()), "median": float(values.median()),
            "p95": float(values.quantile(.95)), "max": float(values.max())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=os.environ.get("GPSREFINE_DATA_DIR"))
    parser.add_argument("--network", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.data_dir is None:
        parser.error("Set GPSREFINE_DATA_DIR or pass --data-dir")
    graph = load_network(args.network)
    if graph.graph["snapshot"] != "2014-02-28T23:59:59Z":
        raise ValueError("Use the historical road cache from the P2 real-baseline experiment")
    configurations = {
        "default": CleaningConfig(),
        "gap_60": CleaningConfig(max_gap_s=60),
        "speed_35": CleaningConfig(max_speed_m_s=35),
        "drop_55": CleaningConfig(speed_action="drop"),
    }
    windows = []
    for start_line in (1, 2_000_001):
        loaded = read_rome_taxi(args.data_dir / "taxi_february.txt", start_line=start_line, max_rows=50_000)
        assert loaded.lines_read == len(loaded.points) + len(loaded.audit)
        raw = loaded.points
        inner = raw.loc[raw.longitude.between(12.45, 12.53) & raw.latitude.between(41.88, 41.93)]
        vehicle_counts = inner.groupby("vehicle_id", sort=True).size()
        vehicles = vehicle_counts[vehicle_counts.ge(20)].index[:20]
        selected = inner.loc[inner.vehicle_id.isin(vehicles)].sort_values(
            ["vehicle_id", "timestamp", "source_line", "point_id"]
        ).groupby("vehicle_id", sort=False).head(300)
        if selected.empty:
            raise ValueError(f"Empty fixed population at line {start_line}")
        population_ids = set(selected.point_id)
        runs = []
        reference = None
        for name, config in configurations.items():
            cleaned = segment_and_clean(raw, config)
            assert len(raw) == len(cleaned.points) + cleaned.audit.action.eq("drop").sum()
            points = cleaned.points.loc[cleaned.points.point_id.isin(population_ids)].copy()
            if points.empty:
                raise ValueError(f"Cleaning removed the full population at line {start_line}")
            candidates = build_candidates(points, graph, CandidateConfig(50, 8))
            matches = nearest_road(points, candidates)
            assert matches.points.point_id.tolist() == points.point_id.tolist()
            assert matches.points.point_id.is_unique
            distances = matches.points.loc[matches.points.status.eq("matched"), "distance_m"].astype(float)
            assert distances.between(0, 50).all()
            assert candidates.candidates.groupby("point_id").size().le(8).all()
            assert matches.points.loc[matches.points.status.eq("unmatched"), "reason"].notna().all()
            comparison = matches.points.set_index("point_id")[["edge_id", "distance_m", "status", "reason"]]
            if reference is None:
                reference = comparison
            common = reference.index.intersection(comparison.index)
            assert comparison.loc[common].equals(reference.loc[common])
            population_audit = cleaned.audit.loc[cleaned.audit.point_id.isin(population_ids)]
            dropped = int(population_audit.action.eq("drop").sum())
            assert len(selected) == len(points) + dropped
            sizes = points.groupby("segment_id").size()
            runs.append({
                "configuration": name, "cleaning_config": asdict(config),
                "window_retained": len(cleaned.points),
                "window_segments": int(cleaned.points.segment_id.nunique()),
                "window_audit": counts(cleaned.audit.action + "/" + cleaned.audit.reason),
                "population_retained": len(points), "population_dropped": dropped,
                "population_vehicles": int(points.vehicle_id.nunique()),
                "population_segments": len(sizes), "population_single_point_segments": int(sizes.eq(1).sum()),
                "population_flagged": int(points.is_flagged.sum()),
                "population_audit": counts(population_audit.action + "/" + population_audit.reason),
                "candidate_rows": len(candidates.candidates),
                "points_at_candidate_cap": int(candidates.candidates.groupby("point_id").size().eq(8).sum()),
                "point_status": counts(matches.points.status),
                "unmatched_reasons": counts(matches.points.reason.dropna()),
                "segment_status": counts(matches.segments.status),
                "coverage_of_retained": len(distances) / len(points),
                "coverage_of_original_population": len(distances) / len(selected),
                "distance_m": distance_summary(distances),
                "common_points_with_default": len(common), "common_assignments_equal": True,
            })
            print(f"Window {start_line}, {name}: {len(points)} retained, {len(distances)} matched", flush=True)
        windows.append({"start_line": start_line, "lines_read": loaded.lines_read,
                        "parsed": len(raw), "rejected": len(loaded.audit),
                        "eligible_vehicles": int(vehicle_counts.ge(20).sum()),
                        "population_points": len(selected), "population_vehicles": len(vehicles), "runs": runs})
    summary = {
        "source": "CRAWDAD roma/taxi, DOI 10.15783/C7QC7M",
        "sampling": "In each 50000-line window, take the first 20 lexicographically sorted vehicles with >=20 inner-box observations, then each vehicle's first 300 inner-box observations in timestamp/source-line order. Freeze IDs before cleaning the full window.",
        "inner_box_wsen": [12.45, 41.88, 12.53, 41.93],
        "roads": {"source": graph.graph["source"], "snapshot": graph.graph["snapshot"],
                  "crs": graph.graph["crs"], "nodes": graph.number_of_nodes(), "directed_edges": graph.number_of_edges(),
                  "graphml_sha256": hashlib.sha256(args.network.read_bytes()).hexdigest()},
        "candidate_config": {"search_radius_m": 50, "top_k": 8},
        "versions": {name: version(name) for name in ["osmnx", "geopandas", "networkx", "shapely", "pandas", "numpy", "pyproj"]},
        "windows": windows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

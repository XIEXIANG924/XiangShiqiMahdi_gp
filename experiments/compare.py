"""Run a paired comparison on fixed Rome samples. Only export aggregate results."""

import argparse
import hashlib
import json
import os
import platform
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from gpsrefine.baseline import nearest_road
from gpsrefine.candidates import CandidateConfig, build_candidates
from gpsrefine.cleaning import CleaningConfig, segment_and_clean
from gpsrefine.hmm import HMMConfig, match_hmm
from gpsrefine.io import POINT_ORDER, read_rome_taxi
from gpsrefine.metrics import common_residuals, evaluate
from gpsrefine.roads import load_network

SNAPSHOT = "2014-02-28T23:59:59Z"
WINDOWS = (1, 2_000_001)
WINDOW_SIZE = 50_000
SEARCH = CandidateConfig(50, 8)
MODEL = HMMConfig()
CLEANING = {
    "default": CleaningConfig(),
    "gap_60": CleaningConfig(max_gap_s=60),
    "speed_35": CleaningConfig(max_speed_m_s=35),
    "drop_55": CleaningConfig(speed_action="drop"),
}


def fixed_ids(raw):
    """Use Xiang's P2 sample rule before cleaning, independent of the model."""
    inner = raw.loc[raw.longitude.between(12.45, 12.53) & raw.latitude.between(41.88, 41.93)]
    counts = inner.groupby("vehicle_id", sort=True).size()
    vehicles = counts[counts.ge(20)].index[:20]
    selected = inner.loc[inner.vehicle_id.isin(vehicles)].sort_values(POINT_ORDER)
    return set(selected.groupby("vehicle_id", sort=False).head(300).point_id)


def contiguous_sample(cleaned, ids):
    """Split at every excursion outside the selection in the full cleaned order."""
    keep = cleaned.point_id.isin(ids)
    sample = cleaned.loc[keep].copy()
    if sample.empty:
        raise ValueError("No retained points in the fixed sample")
    # Keep the original boundaries and break if the predecessor was omitted.
    start = ~keep.shift(fill_value=False) | cleaned.segment_id.ne(cleaned.segment_id.shift())
    start = start.fillna(True)
    sample["segment_id"] = "run:" + start.cumsum().loc[keep].astype(str)
    return sample


def compare(points, graph, candidates, model=MODEL):
    """Time only matching. Use the same search results and cap for both methods."""
    t0 = perf_counter()
    nearest = nearest_road(points, candidates)
    t1 = perf_counter()
    hmm = match_hmm(points, candidates, graph, model)
    t2 = perf_counter()
    report = {}
    for name, result, duration in (("nearest", nearest, t1 - t0), ("hmm", hmm, t2 - t1)):
        stats = evaluate(points, result, graph, max_route_m=model.max_route_m, elapsed_s=duration)
        if stats["within_segment_pairs"] != len(points) - points.segment_id.nunique():
            raise ValueError("Incorrect pair accounting")
        report[name] = stats
    if not nearest.points[["point_id", "status"]].equals(hmm.points[["point_id", "status"]]):
        raise ValueError("Expected both implementations to snap every point with candidates")
    report["common_residual_m"] = common_residuals(points, nearest, hmm)
    shared = nearest.points.status.eq("matched")
    report["different_directed_edges"] = int(
        (shared & nearest.points.edge_id.ne(hmm.points.edge_id)).sum()
    )
    return report


def continuous_segment(cleaned):
    """Match the P2 real-baseline selection, including its stable tie break."""
    inside = cleaned.longitude.between(12.45, 12.53) & cleaned.latitude.between(41.88, 41.93)
    sizes = cleaned.groupby("segment_id", sort=True).size()
    whole = inside.groupby(cleaned.segment_id).all()
    eligible = sizes[whole & sizes.ge(20)]
    if eligible.empty:
        raise ValueError("No complete segment within the inner box")
    longest = eligible.sort_values(ascending=False, kind="stable").index[0]
    return cleaned.loc[cleaned.segment_id.eq(longest)].head(300).copy(), len(eligible)


def run_continuous(path, graph):
    """Run the primary comparison on one continuous segment before any spatial subset."""
    loaded = read_rome_taxi(path, max_rows=WINDOW_SIZE)
    cleaned = segment_and_clean(loaded.points, CLEANING["default"])
    points, eligible = continuous_segment(cleaned.points)
    if len(points) != 300 or loaded.lines_read != WINDOW_SIZE:
        raise ValueError("Expected the full P2 continuous sample")
    candidates = build_candidates(points, graph, SEARCH)
    result = compare(points, graph, candidates)
    print("Continuous 300", result["nearest"]["continuity"], result["hmm"]["continuity"],
          flush=True)
    return {"eligible_segments": eligible, "flagged": int(points.is_flagged.sum()),
            "candidate_rows": len(candidates.candidates), "cleaning": asdict(CLEANING["default"]),
            **result}


def run_window(path, start, graph, configs):
    loaded = read_rome_taxi(path, start_line=start, max_rows=WINDOW_SIZE)
    if loaded.lines_read != WINDOW_SIZE or len(loaded.points) + len(loaded.audit) != WINDOW_SIZE:
        raise ValueError("Expected a complete 50,000-line window")
    ids = fixed_ids(loaded.points)
    runs = []
    for name in configs:
        config = CLEANING[name]
        cleaned = segment_and_clean(loaded.points, config)
        points = contiguous_sample(cleaned.points, ids)
        drops = cleaned.audit.action.eq("drop") & cleaned.audit.point_id.isin(ids)
        if len(points) + drops.sum() != len(ids):
            raise ValueError("Incorrect population accounting")
        original_count = cleaned.points.loc[cleaned.points.point_id.isin(ids), "segment_id"].nunique()
        candidates = build_candidates(points, graph, SEARCH)
        result = compare(points, graph, candidates)
        runs.append({
            "configuration": name, "cleaning": asdict(config), "dropped": int(drops.sum()),
            "flagged": int(points.is_flagged.sum()), "original_segments": int(original_count),
            "selection_breaks": int(points.segment_id.nunique() - original_count),
            "singletons": int(points.groupby("segment_id").size().eq(1).sum()),
            "candidate_rows": len(candidates.candidates), **result,
        })
        print(start, name, len(points), result["nearest"]["continuity"], result["hmm"]["continuity"],
              flush=True)
    return {"start_line": start, "lines_read": loaded.lines_read, "rejected": len(loaded.audit),
            "population": len(ids), "runs": runs}


def run(data_dir, network, *, sensitivity=False):
    """Use a local drive graph and private trace. No download or per-point export."""
    graph = load_network(network)
    if graph.graph["snapshot"] != SNAPSHOT:
        raise ValueError(f"Expected the P2 road snapshot {SNAPSHOT}")
    configs = tuple(CLEANING) if sensitivity else ("default",)
    path = Path(data_dir) / "taxi_february.txt"
    return {
        "source": "Bracciale et al., CRAWDAD roma/taxi, DOI 10.15783/C7QC7M",
        "sampling": "P2 fixed IDs, full-window cleaning, split at omitted retained observations",
        "roads": {"source": graph.graph["source"], "snapshot": SNAPSHOT,
                  "nodes": len(graph), "directed_edges": graph.number_of_edges(),
                  "crs": graph.graph["crs"], "bounds_wsen": [12.44, 41.87, 12.54, 41.94],
                  "filter": "OSMnx drive",
                  "graphml_sha256": hashlib.sha256(Path(network).read_bytes()).hexdigest()},
        "search": vars(SEARCH), "model": asdict(MODEL),
        "python": platform.python_version(),
        "versions": {p: version(p) for p in ("pandas", "geopandas", "numpy", "shapely",
                                             "networkx", "pyproj", "osmnx")},
        "continuous": run_continuous(path, graph),
        "windows": [run_window(path, start, graph, configs) for start in WINDOWS],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=os.environ.get("GPSREFINE_DATA_DIR"))
    parser.add_argument("--network", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sensitivity", action="store_true", help="Also run the three P2 alternatives")
    args = parser.parse_args()
    if not args.data_dir or args.output.exists():
        parser.error("Provide a data directory and an unused output path")
    summary = run(args.data_dir, args.network, sensitivity=args.sensitivity)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        out.write(json.dumps(summary, indent=2, allow_nan=False) + "\n")

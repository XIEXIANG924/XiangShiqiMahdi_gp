"""Measure position errors on invented eastbound trips with known reference points."""

import argparse
import json
from pathlib import Path
from random import Random

import networkx as nx
import pandas as pd
from pyproj import Transformer

from gpsrefine.baseline import nearest_road
from gpsrefine.candidates import build_candidates
from gpsrefine.cleaning import segment_and_clean
from gpsrefine.hmm import match_hmm
from gpsrefine.roads import NETWORK_CRS, prepare_network

SEED = 44
TRACKS = 20
STEPS = 20
SPACING = 30
SEPARATION = 20
NOISE = 8.0


def fixture(seed=SEED):
    """Return cleaned WGS84 observations, two projected roads and indexed truth."""
    rng = Random(seed)
    x0, y0 = 292600, 4641700
    graph = nx.MultiDiGraph(crs=NETWORK_CRS)
    for i in (0, 1):
        for j in (0, 1):
            graph.add_node(2 * i + j, x=x0 + j * (STEPS + 1) * SPACING, y=y0 + i * SEPARATION)
        graph.add_edge(2 * i, 2 * i + 1)
    graph = prepare_network(graph, "invented parallel roads", "toy-v1")
    to_gps = Transformer.from_crs(NETWORK_CRS, 4326, always_xy=True)
    records, truth = [], []
    times = pd.date_range("2026-01-01", periods=STEPS, freq="5s", tz="UTC")
    for trip in range(TRACKS):
        for i, t in enumerate(times):
            x = x0 + (i + 1) * SPACING
            y = y0 + (trip % 2) * SEPARATION
            px, py = x + rng.gauss(0, NOISE), y + rng.gauss(0, NOISE)
            pid = f"toy:{trip}:{i}"
            lon, lat = to_gps.transform(px, py)
            records.append((pid, f"trip{trip:02}", t, lon, lat, len(records) + 1))
            truth.append((pid, x, y, px, py))
    raw = pd.DataFrame(records, columns=["point_id", "vehicle_id", "timestamp",
                                         "longitude", "latitude", "source_line"])
    reference = pd.DataFrame(truth, columns=["point_id", "x", "y", "raw_x", "raw_y"])
    return segment_and_clean(raw).points, graph, reference.set_index("point_id")


def errors(dx, dy):
    """Summarize Euclidean distances to the known locations, in metres."""
    squared = dx ** 2 + dy ** 2
    distance = squared ** 0.5
    return {"n": len(distance), "mean_m": float(distance.mean()),
            "rmse_m": float(squared.mean() ** 0.5), "p95_m": float(distance.quantile(.95))}


def experiment(seed=SEED):
    points, graph, truth = fixture(seed)
    candidates = build_candidates(points, graph)
    methods = {"nearest": nearest_road(points, candidates), "hmm": match_hmm(points, candidates, graph)}
    scores = {"raw": errors(truth.raw_x - truth.x, truth.raw_y - truth.y)}
    for name, result in methods.items():
        rows = result.points.set_index("point_id").loc[truth.index]
        if not rows.status.eq("matched").all():
            raise ValueError("This benchmark requires all reference points to be matched")
        scores[name] = errors(rows.projected_x - truth.x, rows.projected_y - truth.y)
    return {"seed": seed, "trips": TRACKS, "points_per_trip": STEPS, "spacing_m": SPACING,
            "separation_m": SEPARATION, "axis_noise_sd_m": NOISE, "position_error": scores}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    summary = experiment()
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        out.write(json.dumps(summary, indent=2, allow_nan=False) + "\n")

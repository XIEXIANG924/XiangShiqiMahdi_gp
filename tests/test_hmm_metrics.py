"""Offline checks with invented directed networks, including a brute-force oracle."""

import json
from itertools import product
from math import hypot, log
from pathlib import Path

import networkx as nx
import pandas as pd
import pytest
from pyproj import Transformer
from shapely.geometry import LineString

from gpsrefine.baseline import nearest_road
from gpsrefine.candidates import CandidateConfig, build_candidates
from gpsrefine.cleaning import segment_and_clean
from gpsrefine.io import read_rome_taxi
from gpsrefine.hmm import HMMConfig, Router, match_hmm
from gpsrefine.metrics import common_residuals, evaluate
from gpsrefine.roads import NETWORK_CRS, prepare_network
from gpsrefine.trajectory import geodesic_distance_m

FIXTURES = Path(__file__).parent / "fixtures"
TOY = json.loads((FIXTURES / "mahdi/parallel.json").read_text())
X, Y = TOY["origin"]
A, B = map(tuple, TOY["edges"])
TO_GPS = Transformer.from_crs(NETWORK_CRS, 4326, always_xy=True)


def network(*extra):
    graph = nx.MultiDiGraph(crs=NETWORK_CRS)
    for i, (x, y) in enumerate(TOY["nodes"]):
        graph.add_node(i, x=X + x, y=Y + y)
    graph.add_edges_from([A, B, *extra])
    return prepare_network(graph, "invented", "test")


def observations(positions):
    coords = [TO_GPS.transform(X + x, Y + y) for x, y in positions]
    points = pd.DataFrame(coords, columns=["longitude", "latitude"], dtype=float)
    points["point_id"] = [f"p{i}" for i in range(len(points))]
    points["segment_id"] = "s"
    return points


def example(positions, radius=25, graph=None):
    if graph is None:
        graph = network()
    points = observations(positions)
    return points, build_candidates(points, graph, CandidateConfig(radius)), graph


def test_wrong_nearest_road_and_denominators():
    p, c, g = example(TOY["observations"])
    baseline = nearest_road(p, c)
    hmm = match_hmm(p, c, g)
    assert baseline.points.edge_id.tolist() == [A, B, A]
    assert hmm.points.edge_id.tolist() == list(map(tuple, TOY["truth"]))
    assert hmm.points.columns.tolist() == baseline.points.columns.tolist()
    assert hmm.points.point_id.tolist() == p.point_id.tolist()
    assert hmm.segments.status.tolist() == ["matched"]
    a, b = evaluate(p, baseline, g), evaluate(p, hmm, g, elapsed_s=.5)
    assert a["continuity"] == {"numerator": 0, "denominator": 2, "rate": 0}
    assert a["no_path"] == 2 and a["segments_with_failed_or_missing_steps"] == 1
    assert b["continuity"] == {"numerator": 2, "denominator": 2, "rate": 1}
    assert b["residual_m"]["mean"] == pytest.approx(16 / 3)
    assert b["residual_m"]["p95"] == pytest.approx(11.9)
    assert b["points_per_s"] == 6
    assert common_residuals(p, baseline, hmm)["nearest"]["mean"] == pytest.approx(10 / 3)


def test_partial_edges_cycles_and_parallel_edge_weights():
    g = network((1, 0, 0), (1, 2, 0), (1, 2, 1))
    # Make the second keyed connector longer. The route must use projected lengths.
    g.edges[1, 2, 1]["length_m"] = 200
    g.edges[1, 2, 1]["length"] = 1
    r = Router(g)
    assert r.route(A, 10, A, 75) == (65, None)
    assert r.route(A, 10, A, 10) == (0, None)
    assert r.route(A, 75, A, 10) == (135, None)
    assert r.route(A, 75, (1, 2, 1), 140) == (165, None)
    assert r.route(A, 75, B, 10)[0] == pytest.approx(25 + hypot(100, 20) + 10)
    assert r.route(A, 100, (1, 0, 0), 0) == (0, None)
    assert r.route(B, 80, B, 30) == (None, "no_path")


def test_route_budget_includes_partial_edges_and_distinguishes_disconnection():
    r = Router(network((1, 2, 0)), 105)
    assert r.route(A, 90, B, 0) == (None, "route_limit")
    assert r.route(B, 70, A, 5) == (None, "no_path")
    r = Router(network((1, 2, 0)), 50)
    assert r.route(A, 100, B, 0) == (None, "route_limit")
    assert r.route(A, 10, A, 60) == (50, None)
    assert r.route(A, 10, A, 61) == (None, "route_limit")


@pytest.mark.parametrize("beta", [2, 20, 200])
def test_viterbi_matches_exhaustive_search(beta):
    # A cycle makes all 16 paths feasible. This oracle uses an unbounded
    # pairwise shortest path and scores full sequences, without HMM helpers.
    g = network((1, 2, 0), (3, 0, 0))
    p, c, _ = example([(5, 1), (32, 18), (62, 18), (90, 2)], graph=g)
    options = [[r for r in c.candidates.itertuples() if r.point_id == pid and r.edge_id in (A, B)]
               for pid in p.point_id]
    c.candidates = c.candidates[c.candidates.edge_id.isin([A, B])].copy()
    c.candidates["rank"] = c.candidates.groupby("point_id").cumcount() + 1
    gps = list(zip(p.longitude, p.latitude))

    def cost(path):
        penalty = sum(.5 * (s.distance_m / 10) ** 2 for s in path)
        for t, (a, b) in enumerate(zip(path, path[1:])):
            observed = geodesic_distance_m(*gps[t], *gps[t + 1])
            if a.edge_id == b.edge_id:
                distance = b.offset_m - a.offset_m
            else:
                middle = nx.shortest_path_length(g, a.edge_id[1], b.edge_id[0], weight="length_m")
                distance = 100 - a.offset_m + middle + b.offset_m
            penalty += abs(distance - observed) / beta + log(beta)
        return penalty

    paths = list(product(*options))
    assert len(paths) == 16
    expected = min(paths, key=cost)
    result = match_hmm(p, c, g, HMMConfig(beta_m=beta))
    assert result.points.edge_id.tolist() == [r.edge_id for r in expected]


def test_ties_and_reordered_candidates():
    p, c, g = example([(10, 10), (40, 10), (70, 10)])
    c.candidates = c.candidates.iloc[::-1]
    result = match_hmm(p, c, g)
    assert result.points.edge_id.tolist() == [A, A, A]
    pd.testing.assert_frame_equal(match_hmm(p, c, g).points, result.points)


def test_dead_state_cannot_reappear_without_a_restart():
    p, c, g = example([(10, 0), (40, 11), (60, 20), (80, 20)], radius=12)
    result = match_hmm(p, c, g)
    assert result.points.edge_id.tolist() == [A, A, B, B]
    assert result.points.reason.tolist() == [None, None, "restart_no_path", None]
    assert result.segments.status.tolist() == ["partial"]
    report = evaluate(p, result, g)
    assert report["continuity"]["rate"] == pytest.approx(2/3)
    assert report["coverage"]["rate"] == 1 and report["no_path"] == 1


def test_limit_restart():
    p, c, g = example([(5, 0), (60, 0)], radius=8)
    result = match_hmm(p, c, g, HMMConfig(max_route_m=40))
    assert result.points.reason.iloc[1] == "restart_route_limit"
    assert evaluate(p, result, g, max_route_m=40)["route_limit"] == 1


def test_gap_preserves_reason_and_excludes_both_steps():
    p, c, g = example([(5, 0), (50, 10), (75, 0), (90, 0)], radius=5)
    m = match_hmm(p, c, g)
    assert m.points.reason.tolist() == [None, "no_road_within_radius", None, None]
    assert m.points.edge_id.tolist() == [A, None, A, A]
    r = evaluate(p, m, g)
    assert r["coverage"]["rate"] == .75
    assert r["within_segment_pairs"] == 3 and r["excluded_pairs"] == 2
    assert r["continuity"]["denominator"] == 1
    assert r["connected_over_all_pairs"]["rate"] == pytest.approx(1/3)


@pytest.mark.parametrize("positions", [[], [(20, 550)], [(20, 0)]])
def test_short_inputs(positions):
    p, c, g = example(positions)
    m = match_hmm(p, c, g)
    r = evaluate(p, m, g)
    assert r["continuity"]["rate"] is None
    if not positions:
        assert r["coverage"]["rate"] is None and r["segments"] == 0
    elif positions[0][1] == 550:
        assert m.points.reason.iloc[0] == "outside_network_extent"
        assert r["segment_status"] == {"unmatched": 1}
        assert r["residual_m"]["p95"] is None
    else:
        assert r["segment_status"] == {"too_short": 1}
        assert r["matched"] == 1


def test_interleaved_segments_stops_and_batch_subset():
    p, c, g = example([(20, 0), (10, 20), (20, 0), (25, 20)])
    p["segment_id"] = ["a", "b", "a", "b"]
    m = match_hmm(p, c, g)
    assert m.points.edge_id.tolist() == [A, B, A, B]
    assert evaluate(p, m, g)["within_segment_pairs"] == 2
    assert match_hmm(p.iloc[::2], c, g).points.edge_id.tolist() == [A, A]


@pytest.mark.parametrize("name", ["sigma_m", "beta_m", "max_route_m"])
@pytest.mark.parametrize("value", [0, -1, float("inf"), float("nan")])
def test_invalid_config(name, value):
    with pytest.raises(ValueError, match=name):
        HMMConfig(**{name: value})


def test_invalid_points_and_search():
    p, c, g = example([(1, 1), (20, 3)])
    with pytest.raises(ValueError, match="unique"):
        match_hmm(p.assign(point_id="dup"), c, g)
    with pytest.raises(ValueError, match="vehicle_id"):
        match_hmm(p.assign(vehicle_id=["x", "y"]), c, g)
    with pytest.raises(ValueError, match="timestamp"):
        match_hmm(p.assign(timestamp=[2, 1]), c, g)
    with pytest.raises(ValueError, match="segment_id"):
        match_hmm(p.drop(columns="segment_id"), c, g)
    with pytest.raises(ValueError, match="not included"):
        match_hmm(p, build_candidates(p.head(1), g), g)
    c.candidates.loc[0, "offset_m"] = 500
    with pytest.raises(ValueError, match="offset_m"):
        match_hmm(p, c, g)
    c.metadata["crs"] = "EPSG:4326"
    with pytest.raises(ValueError, match="CRS"):
        match_hmm(p, c, g)


def test_invalid_graph_and_inconsistent_metrics():
    p, c, g = example([(1, 1), (20, 3)])
    with pytest.raises(ValueError, match="eligible"):
        evaluate(p, nearest_road(p.head(1), c), g)
    del g.edges[A]["length_m"]
    with pytest.raises(ValueError, match="length_m"):
        match_hmm(p, c, g)
    g.graph["crs"] = "EPSG:4326"
    with pytest.raises(ValueError, match="CRS"):
        match_hmm(p, c, g)


def test_team_pipeline_reads_cleans_matches_and_accounts_for_gaps():
    """Use Xiang's raw example and Shiqi's keyed road geometry together."""
    toy = json.loads((FIXTURES / "shiqi/toy_network.json").read_text())
    x0, y0 = toy["origin"]
    roads = nx.MultiDiGraph(crs=NETWORK_CRS)
    for node, (x, y) in toy["nodes"].items():
        roads.add_node(int(node), x=x0+x, y=y0+y)
    for u, v, k, *via in toy["edges"]:
        coords = [toy["nodes"][str(u)], *(via[0] if via else []), toy["nodes"][str(v)]]
        line = LineString([(x0+x, y0+y) for x, y in coords])
        roads.add_edge(u, v, key=k, geometry=line)
    graph = prepare_network(roads, "invented", "toy-1")
    trace = read_rome_taxi(FIXTURES / "xiang/rome_taxi_example.txt", max_rows=9, chunk_size=2)
    points = segment_and_clean(trace.points).points
    candidates = build_candidates(points, graph)
    snapshot = candidates.candidates.copy()
    nearest = nearest_road(points, candidates)
    hmm = match_hmm(points, candidates, graph)
    pd.testing.assert_frame_equal(candidates.candidates, snapshot)
    for result in (nearest, hmm):
        assert result.points.point_id.tolist() == points.point_id.tolist()
        assert result.points.segment_id.tolist() == points.segment_id.tolist()
        report = evaluate(points, result, graph)
        assert report["coverage"] == {"numerator": 3, "denominator": 7, "rate": 3/7}
        assert report["segments"] == 4 and report["within_segment_pairs"] == 3
        assert report["excluded_pairs"] == 2 and report["continuity"]["denominator"] == 1
    assert common_residuals(points, nearest, hmm)["hmm"]["n"] == 3


def test_long_sequence_keeps_finite_scores_and_independent_segment_boundaries():
    p, c, g = example([(10, 0), (20, 1)] * 200, graph=network((1, 0, 0)))
    m = match_hmm(p, c, g)
    assert len(m.points) == 400
    assert m.segments.status.tolist() == ["matched"]
    assert evaluate(p, m, g)["continuity"]["numerator"] == 399


def test_legal_turn_instead_of_wrong_direction():
    g = network((1, 3, 0), (3, 2, 0))
    p, c, _ = example([(75, 0), (100, 8), (80, 20)], radius=5, graph=g)
    result = match_hmm(p, c, g)
    assert result.points.edge_id.tolist() == [A, (1, 3, 0), (3, 2, 0)]
    assert evaluate(p, result, g)["continuity"]["rate"] == 1

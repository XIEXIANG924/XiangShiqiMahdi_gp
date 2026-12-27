"""
Offline tests of road preparation, candidate search and the nearest-road baseline.

Toy network (metres): 1 <-> 2 -> 3 along y = 0, a bent road 2 -> 4 through
(150, 50), and a parallel one-way road 5 -> 6 along y = 20.
"""

import json
import unittest
from pathlib import Path

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
from shapely.geometry import LineString, Point

from gpsrefine.baseline import nearest_road
from gpsrefine.candidates import (
    CandidateConfig, build_candidates, emission_score, project_point, snap_point,
)
from gpsrefine.cleaning import segment_and_clean
from gpsrefine.io import read_rome_taxi
from gpsrefine.roads import NETWORK_CRS, prepare_network

FIXTURES = Path(__file__).parent / "fixtures"
TOY = json.loads((FIXTURES / "shiqi" / "toy_network.json").read_text(encoding="utf-8"))
X0, Y0 = TOY["origin"]


def toy_graph(crs=NETWORK_CRS):
    """Build the toy network from the JSON file."""
    graph = nx.MultiDiGraph(crs=crs)
    for node, (x, y) in TOY["nodes"].items():
        graph.add_node(int(node), x=X0 + x, y=Y0 + y)
    for u, v, key, *middle in TOY["edges"]:
        graph.add_edge(u, v, key=key)
        if middle:
            path = [TOY["nodes"][str(u)]] + middle[0] + [TOY["nodes"][str(v)]]
            graph.edges[u, v, key]["geometry"] = LineString([(X0 + x, Y0 + y) for x, y in path])
    return graph


def gps(positions, segments=None):
    """Turn toy positions in metres into a table of WGS84 observations."""
    xs = [X0 + x for x, y in positions]
    ys = [Y0 + y for x, y in positions]
    lonlat = gpd.points_from_xy(xs, ys, crs=NETWORK_CRS).to_crs("EPSG:4326")
    return pd.DataFrame({
        "point_id": [f"p{i}" for i in range(len(positions))],
        "segment_id": segments or ["s"] * len(positions),
        "longitude": lonlat.x,
        "latitude": lonlat.y,
    })


class TestProjection(unittest.TestCase):
    def test_horizontal_segment(self):
        cases = [((3, 4), 0.3), ((-5, 2), 0), ((15, -2), 1), ((0, 0), 0), ((10, 0), 1)]
        for point, expected in cases:
            with self.subTest(point=point):
                self.assertAlmostEqual(project_point(point, (0, 0), (10, 0)), expected)

    def test_diagonal_segment(self):
        self.assertAlmostEqual(project_point((0, 10), (0, 0), (10, 10)), 0.5)

    def test_segment_of_zero_length(self):
        self.assertEqual(project_point((3, 4), (1, 1), (1, 1)), 0)

    def test_offset_along_bent_line(self):
        result = snap_point((13, 5), [(0, 0), (10, 0), (10, 10)])
        np.testing.assert_allclose(result, (3, 10, 5, 15))

    def test_same_distance_as_shapely(self):
        line = LineString([(0, 0), (7, 3), (12, -4), (20, 1)])
        for x in range(-4, 25, 3):
            for y in range(-8, 9, 4):
                distance, snap_x, snap_y, offset = snap_point((x, y), line.coords)
                self.assertAlmostEqual(distance, line.distance(Point(x, y)))
                self.assertAlmostEqual(line.distance(Point(snap_x, snap_y)), 0)
                self.assertAlmostEqual(line.interpolate(offset).distance(Point(snap_x, snap_y)), 0)


class TestNetwork(unittest.TestCase):
    def test_wrong_crs(self):
        for crs in [None, "EPSG:4326", "EPSG:32632"]:
            with self.subTest(crs=crs):
                with self.assertRaisesRegex(ValueError, "CRS"):
                    prepare_network(toy_graph(crs), "invented", "toy-1")
                with self.assertRaisesRegex(ValueError, "CRS"):
                    build_candidates(gps([(0, 0)]), toy_graph(crs))

    def test_length_is_added_to_a_copy(self):
        graph = toy_graph()
        prepared = prepare_network(graph, "invented", "toy-1")
        self.assertNotIn("length_m", graph.edges[1, 2, 0])
        self.assertAlmostEqual(prepared.edges[2, 4, 0]["length_m"], 2 * np.sqrt(50**2 + 50**2))

    def test_reversed_geometry(self):
        graph = toy_graph()
        graph.edges[2, 4, 0]["geometry"] = graph.edges[2, 4, 0]["geometry"].reverse()
        with self.assertRaisesRegex(ValueError, "does not run"):
            prepare_network(graph, "invented", "toy-1")


class TestCandidates(unittest.TestCase):
    def setUp(self):
        self.network = prepare_network(toy_graph(), "invented", "toy-1")

    def search(self, positions, radius, top_k=8):
        return build_candidates(gps(positions), self.network, CandidateConfig(radius, top_k)).candidates

    def test_two_way_road_is_a_tie(self):
        found = self.search([(30, 4)], radius=10)
        self.assertEqual(found["edge_id"].tolist(), [(1, 2, 0), (2, 1, 0)])
        self.assertEqual(found["rank"].tolist(), [1, 2])
        np.testing.assert_allclose(found["distance_m"], [4, 4], atol=1e-3)
        np.testing.assert_allclose(found["offset_m"], [30, 70], atol=1e-3)
        np.testing.assert_allclose(found["projected_x"], X0 + 30, atol=1e-3, rtol=0)

    def test_parallel_roads(self):
        found = self.search([(30, 11)], radius=15)
        self.assertEqual(found["edge_id"].tolist(), [(5, 6, 0), (1, 2, 0), (2, 1, 0)])
        np.testing.assert_allclose(found["distance_m"], [9, 11, 11], atol=1e-3)

    def test_junction(self):
        found = self.search([(100, -3)], radius=5)
        self.assertEqual(found["edge_id"].tolist(), [(1, 2, 0), (2, 1, 0), (2, 3, 0), (2, 4, 0)])
        np.testing.assert_allclose(found["offset_m"], [100, 0, 0, 0], atol=1e-3)

    def test_radius_and_top_k(self):
        self.assertEqual(len(self.search([(30, 11)], radius=10)), 1)
        self.assertEqual(self.search([(30, 11)], radius=15, top_k=2)["rank"].tolist(), [1, 2])

    def test_edge_order_does_not_matter(self):
        reordered = nx.MultiDiGraph(**self.network.graph)
        reordered.add_nodes_from(self.network.nodes(data=True))
        reordered.add_edges_from(reversed(list(self.network.edges(keys=True, data=True))))
        points = gps([(30, 11), (100, -3)])
        pd.testing.assert_frame_equal(
            build_candidates(points, self.network).candidates,
            build_candidates(points, reordered).candidates,
        )

    def test_points_without_candidates(self):
        points = gps([(30, 4), (30, 70), (5000, 0)])
        result = build_candidates(points, self.network, CandidateConfig(10))
        self.assertEqual(result.points["status"].tolist(), ["ok", "no_candidate", "no_candidate"])
        self.assertEqual(
            result.points["reason"].tolist(),
            [None, "no_road_within_radius", "outside_network_extent"],
        )
        self.assertEqual(result.candidates["point_id"].unique().tolist(), ["p0"])
        self.assertEqual(result.metadata["snapshot"], "toy-1")

    def test_invalid_input(self):
        points = gps([(0, 0), (1, 0)])
        with self.assertRaisesRegex(ValueError, "unique"):
            build_candidates(points.assign(point_id="same"), self.network)
        with self.assertRaisesRegex(ValueError, "longitude"):
            build_candidates(points.assign(longitude=292600.0), self.network)
        with self.assertRaisesRegex(ValueError, "search_radius_m"):
            CandidateConfig(search_radius_m=0)
        with self.assertRaisesRegex(ValueError, "top_k"):
            CandidateConfig(top_k=0)

    def test_emission_score(self):
        self.assertAlmostEqual(emission_score(0, 1), -0.5 * np.log(2 * np.pi))
        self.assertAlmostEqual(emission_score(0, 10) - emission_score(20, 10), 2)
        with self.assertRaisesRegex(ValueError, "sigma"):
            emission_score(1, 0)


class TestBaseline(unittest.TestCase):
    def setUp(self):
        self.network = prepare_network(toy_graph(), "invented", "toy-1")

    def test_failures_and_segment_status(self):
        points = gps([(30, 4), (30, 70), (30, 19), (30, 75)], segments=["a", "a", "b", "c"])
        result = nearest_road(points, build_candidates(points, self.network, CandidateConfig(10)))
        self.assertEqual(result.points["point_id"].tolist(), ["p0", "p1", "p2", "p3"])
        self.assertEqual(result.points["edge_id"].tolist(), [(1, 2, 0), None, (5, 6, 0), None])
        self.assertEqual(
            result.points["status"].tolist(), ["matched", "unmatched", "matched", "unmatched"],
        )
        self.assertEqual(result.points["reason"].isna().tolist(), [True, False, True, False])
        self.assertEqual(result.segments["status"].tolist(), ["partial", "matched", "unmatched"])

    def test_point_that_was_never_searched(self):
        points = gps([(30, 4), (31, 4)])
        with self.assertRaisesRegex(ValueError, "not included"):
            nearest_road(points, build_candidates(points.head(1), self.network))

    def test_duplicated_points(self):
        points = gps([(30, 4), (31, 4)])
        result = build_candidates(points, self.network)
        with self.assertRaisesRegex(ValueError, "unique"):
            nearest_road(pd.concat([points, points]), result)

    def test_cleaned_trajectory_from_xiang(self):
        path = FIXTURES / "xiang" / "rome_taxi_example.txt"
        points = segment_and_clean(read_rome_taxi(path, max_rows=9, source_id="fixture").points).points
        result = nearest_road(points, build_candidates(points, self.network))
        self.assertEqual(result.points["point_id"].tolist(), points["point_id"].tolist())
        self.assertEqual(result.points["status"].tolist(), ["matched"] * 3 + ["unmatched"] * 4)


if __name__ == "__main__":
    unittest.main()

"""Load and prepare the road network."""

import geopandas as gpd
import networkx as nx
from shapely.geometry import LineString, Point

NETWORK_CRS = "EPSG:32633"  # UTM 33N, metres


def check_crs(graph):
    crs = graph.graph.get("crs")
    if str(crs).upper() != NETWORK_CRS:
        raise ValueError(f"Road network CRS must be {NETWORK_CRS}, got {crs}")


def prepare_network(graph, source, snapshot):
    """
    Check the graph and add geometry and length_m to every edge.

    graph: networkx MultiDiGraph, nodes have projected x and y
    source, snapshot: where the roads come from and their date
    Returns a new graph. Use length_m for route distances.
    """
    if not isinstance(graph, nx.MultiDiGraph):
        raise ValueError("Road network must be a networkx MultiDiGraph")
    check_crs(graph)
    if graph.number_of_edges() == 0:
        raise ValueError("Road network has no edges")

    graph = graph.copy()
    for u, v, key, data in graph.edges(keys=True, data=True):
        start = Point(graph.nodes[u]["x"], graph.nodes[u]["y"])
        end = Point(graph.nodes[v]["x"], graph.nodes[v]["y"])

        if "geometry" not in data:
            data["geometry"] = LineString([start, end])
        line = data["geometry"]

        # the line must go from u to v, otherwise offset_m is wrong
        first = Point(line.coords[0])
        last = Point(line.coords[-1])
        if first.distance(start) > 0.01 or last.distance(end) > 0.01:
            raise ValueError(f"Geometry of edge {(u, v, key)} does not run from u to v")

        data["length_m"] = line.length

    graph.graph["crs"] = NETWORK_CRS
    graph.graph["source"] = source
    graph.graph["snapshot"] = snapshot
    return graph


def get_edges(graph):
    """Put the graph edges in a GeoDataFrame."""
    check_crs(graph)
    ids = []
    lines = []
    for u, v, key, data in graph.edges(keys=True, data=True):
        if "length_m" not in data:
            raise ValueError("Pass the graph through prepare_network first")
        ids.append((u, v, key))
        lines.append(data["geometry"])
    return gpd.GeoDataFrame({"edge_id": ids}, geometry=lines, crs=NETWORK_CRS)


def download_network(bounds, path, snapshot):
    """
    Download OSM drive roads and save them (needs osmnx and internet).

    bounds: study area in degrees (gpsrefine.io.Bounds)
    path: output GraphML file, keep it outside Git
    snapshot: date of the OSM data, e.g. 2026-12-01T00:00:00Z
    """
    import osmnx as ox

    old_settings = ox.settings.overpass_settings
    ox.settings.overpass_settings = old_settings + f'[date:"{snapshot}"]'
    try:
        bbox = (bounds.west, bounds.south, bounds.east, bounds.north)
        graph = ox.graph_from_bbox(bbox, network_type="drive")
    finally:
        ox.settings.overpass_settings = old_settings

    graph = ox.project_graph(graph, to_crs=NETWORK_CRS)
    graph.graph["snapshot"] = snapshot
    ox.save_graphml(graph, path)


def load_network(path):
    """Load a network saved by download_network."""
    import osmnx as ox

    graph = ox.load_graphml(path)
    return prepare_network(graph, "OpenStreetMap contributors, ODbL", graph.graph["snapshot"])

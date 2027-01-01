"""Convert a local historical OSM XML export to a compatible Rome GraphML file."""

import argparse
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx
import osmnx as ox

from gpsrefine.roads import NETWORK_CRS


def prepare(xml: Path, output: Path, snapshot: str) -> None:
    """Apply the OSMnx drive graph clipping procedure to prefiltered XML.

    The caller must supply the actual query date and OSMnx drive-filtered
    ways covering the study box plus at least 500 m. Never overwrite a cache.
    """
    if output.exists():
        raise FileExistsError(output)
    datetime.strptime(snapshot, "%Y-%m-%dT%H:%M:%SZ")
    area = ox.utils_geo.bbox_to_poly((12.44, 41.87, 12.54, 41.94))
    projected, utm = ox.projection.project_geometry(area)
    buffer, _ = ox.projection.project_geometry(projected.buffer(500), crs=utm, to_latlong=True)
    raw = ox.graph_from_xml(xml, simplify=False, retain_all=True)
    # Match OSMnx graph_from_polygon's buffering before simplification.
    nearby = ox.truncate.truncate_graph_polygon(raw, buffer)
    nearby = ox.simplification.simplify_graph(ox.truncate.largest_component(nearby))
    graph = ox.truncate.largest_component(ox.truncate.truncate_graph_polygon(nearby, area))
    counts = ox.stats.count_streets_per_node(nearby, nodes=graph.nodes)
    nx.set_node_attributes(graph, counts, "street_count")
    graph = ox.project_graph(graph, to_crs=NETWORK_CRS)
    graph.graph["snapshot"] = snapshot
    output.parent.mkdir(exist_ok=True, parents=True)
    # Serialize first, then create the destination exclusively.
    with TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / "roads.graphml"
        ox.save_graphml(graph, staged)
        with output.open("xb") as stream:
            stream.write(staged.read_bytes())
    print(f"{graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--snapshot", required=True, help="UTC date used in the Overpass query")
    args = parser.parse_args()
    prepare(args.xml, args.output, args.snapshot)

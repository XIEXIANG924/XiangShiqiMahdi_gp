# Handoff for Shiqi P1 road candidates and baseline

- Date (CET): 2026-12-27
- Owner and GitHub username: Shiqi (`Shiqi-H`)
- Branch: `feature/shiqi-road-candidates`, based on `main` at `d586b57`. The commit and PR are linked in [STATUS](../STATUS.md).
- Status: Complete for P1. Peer review pending.

## Objective and scope

Prepare the road network, find candidate roads for each GPS point, and match each point to its nearest road. HMM, route distances and metrics are outside this module. The code was written with AI assistance (Claude).

## Code and interface changes

| File | Public functions |
|---|---|
| `src/gpsrefine/roads.py` | `prepare_network`, `download_network`, `load_network`, `get_edges` |
| `src/gpsrefine/candidates.py` | `build_candidates`, `CandidateConfig`, `CandidateResult`, `emission_score` |
| `src/gpsrefine/baseline.py` | `nearest_road`, `MatchResult` |

- Input: a table with `point_id`, `segment_id`, `longitude` and `latitude`, such as `CleaningResult.points`, and a network from `prepare_network`.
- `CandidateResult.candidates` has the columns in the API contract. `edge_id` is a tuple `(u, v, key)`.
- `CandidateResult.points` has one row per input point. `status` is `ok` or `no_candidate`. `reason` is `no_road_within_radius` or `outside_network_extent`. The extent is the bounding box of the network.
- `MatchResult.points` has one row per point, with `status` `matched` or `unmatched`. `MatchResult.segments` gives `matched`, `partial` or `unmatched`. A segment with one point can be `matched`.
- Default search: 50 m radius and at most 8 candidates. Both values are provisional.
- New dependencies: networkx, shapely and geopandas. osmnx is in the optional `osm` extra and is only needed to download or load OSM roads.
- No existing interface was changed.

## Data and assumptions

- Roads: © OpenStreetMap contributors, ODbL. `download_network` uses the OSMnx `drive` filter and a fixed snapshot date. Downloaded files stay outside Git.
- The network CRS must be EPSG:32633, in metres. Any other CRS raises `ValueError`.
- The toy network in `tests/fixtures/shiqi/toy_network.json` is invented.
- Raw-data exclusion checked: no taxi records or OSM extracts are included.

## How to run

```sh
python -m pip install -e ".[dev]"
python -m pytest -q tests/test_candidates.py
```

```python
from gpsrefine.baseline import nearest_road
from gpsrefine.candidates import build_candidates

# points: CleaningResult.points, network: result of prepare_network or load_network
candidates = build_candidates(points, network)
result = nearest_road(points, candidates)
```

To download a small area (needs `pip install -e ".[osm]"` and internet):

```python
from gpsrefine.io import Bounds
from gpsrefine.roads import download_network, load_network

area = Bounds(south=41.893, west=12.475, north=41.905, east=12.495)
download_network(area, "../rome.graphml", "2026-12-01T00:00:00Z")
network = load_network("../rome.graphml")
```

## Tests and evidence

Run on macOS with Python 3.12.16 in a new virtual environment without osmnx.

- `python -m pytest -q tests/test_candidates.py`: 19 passed. They cover ties, parallel roads, a junction, search limits, points without candidates and wrong CRS.
- `python -m pytest -q`: 40 passed, 3 failed. The failures are all `test_synthetic_handoff_uses_same_segments_at_each_chunk_size` in `tests/test_ingestion_handoff.py`. Line 34 expects a speed of exactly 0, and this Mac gives 2.4e-11 m/s. They also failed on `main` before this work.
- Manual check with the area above (287 nodes, 472 edges) and 5,000 random points: 3,657 points had candidates. The nearest distances agreed with Shapely within 1e-6 m. The search took about 0.4 s. These are random points, so the counts say nothing about real taxi data.

## Next owner

For Mahdi:

- Use the same `CandidateResult` for the HMM and the baseline, so that the comparison is fair.
- Use the edge attribute `length_m` for route distances, not the OSMnx `length`. `offset_m` is measured in the same projected metres as `length_m`.
- `emission_score(dist, sigma=10.0)` is the log of a normal distribution. The 10 m value is a guess and needs to be tuned.

For Xiang:

- Please compare the speed in `tests/test_ingestion_handoff.py` line 34 with `pytest.approx(0)`.

Known limits:

- On a two-way road both directions have the same distance. The smaller `edge_id` is used, so the baseline does not give the direction of travel.
- A two-way road uses two of the 8 candidate places. In the manual check 491 of 5,000 points reached the limit.
- The baseline ignores time order and can jump between parallel roads.
- Not run on real taxi trajectories yet.

To decide together: which exam call we take. The milestones assume 11 February 2027, and the project must be delivered 9 days before the exam.

Suggested next task: run Xiang's cleaned data through the candidates and the baseline on one agreed study area.

## Review checklist

- [x] Own source changes committed and pushed
- [x] Test and documentation changes included
- [ ] A teammate can run the minimal example
- [x] PR links this handoff and the verification commands

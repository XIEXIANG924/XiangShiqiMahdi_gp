# Implemented API contract

Documents GPSRefine 0.1.0 after integration of PRs #3, #4 and #7. The input, cleaning, candidate, baseline, HMM and evaluation interfaces below are implemented. Defaults remain experimental choices. Proposed breaking changes require team review.

## Data path

`read_rome_taxi → segment_and_clean → build_candidates → nearest_road / match_hmm → evaluate`

| Normalized point field | Type and invariant |
|---|---|
| `point_id` | String. Stable identifier unique within an ingestion run. Logical source name and one-based source line can form the identifier. |
| `vehicle_id` | String. Preserve the source ID as an opaque token. |
| `timestamp` | Timezone-aware pandas datetime in UTC. Interpret the explicit offset in each raw row. Keep local offset or original text in the audit record if needed. |
| `longitude`, `latitude` | float64 in WGS84 degrees. Raw Rome Taxi coordinate pair order is latitude then longitude. Canonical geometric x/y is longitude then latitude. |
| `source_line` | Positive integer for traceability. Avoid publishing records linked to real source lines. |
| `segment_id` | String assigned after segmentation. Unique in the input run. |

Normalize to a pandas DataFrame, stable-sort by vehicle, UTC time and source line. The bounded reader returns an IngestionResult with accepted points, a rejection audit and the number of physical lines read in the requested window. The optional one-based start_line preserves original point IDs and source line numbers. The iterator emits source-ordered chunks for larger input. Do not segment chunks independently when a vehicle may cross a chunk boundary. A segment is a point DataFrame sharing one segment ID, ordered by time. Preserve duplicates in the audit log, resolve them using a documented deterministic rule, and avoid dividing by zero on equal timestamps. A cleaning result contains a retained point table and a separate audit table keyed by point ID with action, reason and configured rule. Keep split boundaries so matchers never bridge a long gap as though it were a single observation step.

Input geometry uses EPSG:4326. Candidate and route computation require EPSG:32633, WGS84 UTM Zone 33N, with projected lengths in metres. With pyproj, explicitly pass longitude then latitude using `always_xy=True`. A CRS mismatch is an input error.

## Candidate and network records

Require `point_id`, `edge_id`, `projected_x`, `projected_y`, `distance_m`, `rank` and `offset_m`. An OSM directed multigraph edge ID is the stable tuple `(u, v, key)` or its unambiguous serialization. `offset_m` is along the directed edge from its start. `rank` is one-based and deterministic by distance then stable edge identifier. Include network CRS and snapshot metadata once per candidate group or result. Search radius, top-k and routing bounds are configuration. A valid input point may have zero candidates. Keep that case distinct from a missing point and report it.

Directed route distance must include partial start/end edges and handle ordered positions along the same edge. An unreachable candidate pair yields an explicit no-path result. Route bounds may truncate the search, which should be identified separately where useful.

## Match and evaluation results

Each matcher returns `MatchResult.points` with one row per attempted point and columns `point_id`, `segment_id`, `edge_id`, `projected_x`, `projected_y`, `distance_m`, `offset_m`, `status`, `reason`. Unmatched measurements are null. `MatchResult.segments` contains `segment_id` and `status`. A snapped singleton is `matched` for the baseline and `too_short` for HMM, and has no transition. HMM restarts use `restart_no_path` or `restart_route_limit` and make the segment partial. Candidate failures use `no_road_within_radius` or `outside_network_extent`. Spatial filtering must split at omitted observations before sequence matching, as implemented by `experiments.compare.contiguous_sample`.

`evaluate` reports coverage, continuity, connected steps over all adjacent pairs, missing-endpoint exclusions, no-path and route-limit counts, matched residual distribution, reasons, segment statuses and optional matcher elapsed time. Rates contain explicit numerators and denominators, with null for an empty denominator. Continuity excludes pairs missing an endpoint and counts restarts as failures. `common_residuals` compares distances on points matched by both methods. Cleaning flags remain in the cleaning audit and experiment summaries. Compare algorithms on the same observations and fixed network. Reserve position-error measures for an experiment with reference coordinates.

```python
# Main call forms. See function docstrings for all reader options.
def read_rome_taxi(path: Path, *, max_rows: int, start_line: int = 1) -> IngestionResult: ...
def segment_and_clean(points: pd.DataFrame, config=CleaningConfig()) -> CleaningResult: ...
def build_candidates(points: pd.DataFrame, graph: nx.MultiDiGraph, config=None) -> CandidateResult: ...
def nearest_road(points: pd.DataFrame, result: CandidateResult) -> MatchResult: ...

def match_hmm(segment: pd.DataFrame, candidates: CandidateResult, graph: nx.MultiDiGraph,
              config=HMMConfig()) -> MatchResult: ...

def evaluate(points: pd.DataFrame, result: MatchResult, graph: nx.MultiDiGraph,
             *, max_route_m=1000.0, elapsed_s=None) -> dict: ...
```

Default cleaning uses a 120 s gap, 55 m/s speed limit and retain-and-flag behavior. Candidates use a 50 m radius and at most eight directed edges, including both directions where present. HMM defaults are `sigma_m=10`, `beta_m=20`, `max_route_m=1000`. Use the same route cap in decoding and evaluation. `CandidateResult` exposes `candidates`, per-point search `points`, and network/configuration `metadata`.

Synthetic canonical CSV:

```csv
point_id,vehicle_id,timestamp,longitude,latitude
demo:1,synthetic,2026-01-01T12:00:00Z,12.5000,41.9000
```

Synthetic candidate record with illustrative projected values:

```json
{"point_id":"demo:1","edge_id":[1,2,0],"projected_x":292625.0,"projected_y":4641696.0,"distance_m":3.0,"rank":1,"offset_m":12.5}
```

## Error handling and dependencies

Report malformed lines, invalid fields or ambiguous axis order through a bounded audit. Quarantine invalid rows instead of silently swapping arbitrary coordinates. Keep no-candidate, outside-area, unrouteable and too-short outcomes in the return contract. Raise a clear exception for missing files, inconsistent projected units or unsupported configuration.

The package requires Python 3.12 or later. Python 3.12 is the tested submission target. Core dependencies are pandas, pyproj, networkx, shapely and geopandas. Pytest is in the `dev` extra and OSMnx is in `osm`. Notebook dependencies and commands are documented in `experiments/README.md`. Propose breaking schema changes in a PR to this file, get feedback from dependent owners and add a migration or compatibility test.

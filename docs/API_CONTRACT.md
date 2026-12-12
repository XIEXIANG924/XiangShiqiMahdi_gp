# Proposed API contract

Status: PROPOSED for team review. The Xiang Phase 1 branch implements the ingestion and cleaning interfaces described below. Road and matcher interfaces are sketches.

## Data path

`read_rome_taxi → segment_and_clean → build_candidates → nearest_road / match_hmm → evaluate`

| Normalized point field | Draft type and invariant |
|---|---|
| `point_id` | String. Stable identifier unique within an ingestion run. Logical source name and one-based source line can form the identifier. |
| `vehicle_id` | String. Preserve the source ID as an opaque token. |
| `timestamp` | Timezone-aware pandas datetime in UTC. Interpret the explicit offset in each raw row. Keep local offset or original text in the audit record if needed. |
| `longitude`, `latitude` | float64 in WGS84 degrees. Raw Rome Taxi coordinate pair order is latitude then longitude. Canonical geometric x/y is longitude then latitude. |
| `source_line` | Positive integer for traceability. Avoid publishing records linked to real source lines. |
| `segment_id` | String assigned after segmentation. Unique in the input run. |

Normalize to a pandas DataFrame, stable-sort by vehicle, UTC time and source line. The bounded reader returns an IngestionResult with accepted points, a rejection audit and the number of physical lines read in the requested window. The optional one-based start_line preserves original point IDs and source line numbers. The iterator emits source-ordered chunks for larger input. Do not segment chunks independently when a vehicle may cross a chunk boundary. A segment is a point DataFrame sharing one segment ID, ordered by time. Preserve duplicates in the audit log, resolve them using a documented deterministic rule, and avoid dividing by zero on equal timestamps. A cleaning result contains a retained point table and a separate audit table keyed by point ID with action, reason and configured rule. Keep split boundaries so matchers never bridge a long gap as though it were a single observation step.

Input geometry and exported map geometry use EPSG:4326. Candidate and route computation use a declared common projected CRS. EPSG:32633 is a proposed WGS84 UTM Zone 33N choice for Rome. Confirm graph CRS and projected length units. With pyproj, explicitly pass longitude then latitude using `always_xy=True`. A CRS mismatch is an input error.

## Candidate and network records

Require `point_id`, `edge_id`, `projected_x`, `projected_y`, `distance_m`, `rank` and `offset_m`. An OSM directed multigraph edge ID is the stable tuple `(u, v, key)` or its unambiguous serialization. `offset_m` is along the directed edge from its start. `rank` is one-based and deterministic by distance then stable edge identifier. Include network CRS and snapshot metadata once per candidate group or result. Search radius, top-k and routing bounds are configuration. A valid input point may have zero candidates. Keep that case distinct from a missing point and report it.

Directed route distance must include partial start/end edges and handle ordered positions along the same edge. An unreachable candidate pair yields an explicit no-path result. Route bounds may truncate the search, which should be identified separately where useful.

## Match and evaluation results

Each matcher returns one row per attempted point with `point_id`, `segment_id`, chosen `edge_id` or null, snapped position or null, `status`, `reason` and optional log score. Include a segment level status such as `matched`, `partial`, `unmatched` or `too_short`. A single observation can be snapped by the baseline but has no transition. For HMM gaps, distinguish a broken sequence from a matched subsegment and never treat a jump across it as connected. Points outside the network extent use an explicit reason when detectable.

Proposed metrics: matched points over eligible input points, connected consecutive matched steps over attempted consecutive steps with matches at both ends, count of excluded or missing transitions, residual distribution in metres for matched points, flags by reason, elapsed seconds, and actual point and segment counts. Report the numerator and denominator with each rate. Compare algorithms on the same observations and fixed network. Label residuals as distance to the chosen road position. Reserve MAE/RMSE/P95 of position error for an experiment with reference coordinates.

```python
# Interface outline. Candidate and HMM functions are still proposals.
def read_rome_taxi(path: Path, *, max_rows: int, start_line: int = 1) -> IngestionResult: ...
def segment_and_clean(points: pd.DataFrame, config: CleaningConfig) -> CleaningResult: ...
def build_candidates(points: pd.DataFrame, graph: nx.MultiDiGraph, config: CandidateConfig) -> CandidateResult: ...
def match_hmm(segment: pd.DataFrame, candidates: CandidateResult, graph: nx.MultiDiGraph) -> MatchResult: ...
```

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

The package uses Python 3.12 or later and setuptools. Phase 1 ingestion and cleaning require pandas and pyproj. Pytest is in the dev extra. Add other dependencies with the PR that uses them. Propose breaking schema changes in a PR to this file, get feedback from dependent owners and add a migration or compatibility test.

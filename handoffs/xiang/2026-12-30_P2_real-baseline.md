# Xiang P2 real Rome Taxi baseline experiment

Recorded 2026-12-30 CET by Xiang (XIEXIANG924). Experiment complete on base commit `c355d08ecbc4fc5d1dd11db1503041728cd5d3ba`, which includes Shiqi's PR #4. Branch `experiment/xiang-real-baseline` contains this record, the aggregate JSON and the reproduction script.

The existing input reader, cleaning, road loading, candidate generation and nearest-road matcher successfully processed a real Rome Taxi segment. All 300 selected observations had a road candidate within 50 m. Mean point-to-road distance was 6.336 m and the 95th percentile was 21.481 m. These measurements establish successful integration and geometric proximity. Ground-truth road assignments are unavailable, so matching accuracy remains unmeasured.

## Data and selection

Input is the locally held CRAWDAD roma/taxi dataset by Bracciale, Bonola, Loreti, Bianchi, Amici and Rabuffi, release 2014-07-17, DOI [10.15783/C7QC7M](https://doi.org/10.15783/C7QC7M). Provenance and the previously recorded full-file digest are in [DATA_SOURCES.md](../../docs/DATA_SOURCES.md). This run reads physical lines 1 through 50,000 of `taxi_february.txt`. It interprets raw coordinates as latitude, longitude, assumes WGS84 and normalizes timestamps to UTC using the existing reader.

Cleaning uses a 120 s gap threshold, a 55 m/s speed threshold and retain-and-flag behavior. All 50,000 rows parsed and were retained, covering 96 vehicles and 469 segments. The audit contains 345 implausible-speed flags and 28 time-gap splits.

The selection rule was fixed before road matching. Among cleaned segments with at least 20 points whose entire geometry lies inside the longitude/latitude box `(12.45, 41.88, 12.53, 41.93)`, choose the longest by point count, breaking ties by segment ID. Match its first 300 chronologically ordered observations. There were 113 eligible segments. The selected observations span 4,399.788358 seconds, approximately 73.3 minutes, and include one retained flagged point. The selection favors long central-city segments and supports a bounded integration check. It does not represent the full dataset. Window boundaries lack surrounding full-file context.

Roads are © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright), queried through OSMnx/Overpass at snapshot `2014-02-28T23:59:59Z`. The outer road box is `(west=12.44, south=41.87, east=12.54, north=41.94)`, with a margin around the selection box. The existing download function uses OSMnx's default drive filter, graph simplification and largest-component behavior. The projected network has 7,720 nodes and 14,906 directed edges in EPSG:32633. The month-end snapshot can differ from roads mapped or used earlier in February, and historical OSM coverage can be incomplete.

Raw observations, vehicle/point identifiers, exact timestamps, matched coordinates and network caches remain local under the existing data policy. The committed output contains aggregate statistics and a fixed study-area box.

## Results

| Measure | Observed value |
|---|---:|
| Selected points / segments | 300 / 1 |
| Candidate radius / maximum per point | 50 m / 8 |
| Candidate rows | 1,798 |
| Matched / unmatched points | 300 / 0 |
| Candidate coverage | 100% |
| Fully matched segments | 1 |
| Mean point-to-road distance | 6.336054 m |
| Median point-to-road distance | 4.071179 m |
| 95th percentile distance | 21.480863 m |
| Maximum distance | 27.104858 m |
| Candidate search plus baseline matching | 0.151 s |

Timing is a single local measurement excluding ingestion, cleaning, download and graph loading. The nearest-road method chooses each observation independently. Direction ties on two-way edges use the edge ID ordering. Route continuity, driving direction and HMM performance remain unevaluated. A retained flagged point is included in the denominator.

The [aggregate JSON](2026-12-30_P2_real-baseline-results.json) includes full precision, dependency versions and the SHA-256 digest of the local GraphML cache. Reuse that cache for identical road inputs. Fresh network downloads and software versions can change serialized graph hashes and results.

## Reproduction

The [script](p2_real_baseline.py) calls the shared modules without changing their APIs or implementations. In a Python 3.12 environment, install the package and the road dependencies, then run from the repository root.

```powershell
python -m pip install -e ".[dev]"
python -m pip install osmnx==2.0.6 geopandas==1.0.1 networkx==3.2.1 shapely==2.1.2 pandas==2.3.0 numpy==2.5.5 pyproj==3.7.2
python handoffs/xiang/p2_real_baseline.py --data-dir ../data --cache-dir cache/p2-real-baseline --output outputs/p2-real-baseline.json
python -m pytest -q
```

The private dataset must already exist in `--data-dir`. The first execution downloads public historical OSM roads, and subsequent executions reuse `cache/p2-real-baseline/rome-central-20140228.graphml`. Compare deterministic aggregate fields with the committed JSON, allowing runtime to vary.

The actual Windows execution used the existing P1 Python 3.12.7 virtual environment with its own packages first and the user's site-packages appended for road dependencies. This avoided a NumPy binary compatibility failure in the general Anaconda environment. The exact launcher was

```powershell
@'
import runpy, sys, site
sys.path.insert(0, 'src')
sys.path.append(site.getusersitepackages())
sys.argv = ['p2_real_baseline.py', '--data-dir', '../data', '--cache-dir', 'cache/p2-real-baseline', '--output', 'handoffs/xiang/2026-12-30_P2_real-baseline-results.json']
runpy.run_path('handoffs/xiang/p2_real_baseline.py', run_name='__main__')
'@ | & ..\XiangShiqiMahdi_gp\.venv\p1\Scripts\python.exe -
```

## Verification and handoff

The experiment assertions passed for input/reject accounting, retained/drop accounting, unchanged point identity and order, one matcher output per selected point, at most eight candidates per point, matched distances in [0, 50] m and explicit reasons for any unmatched rows.

The repository suite, invoked with `pytest.main(['-q'])` through the same virtual environment and source path setup, returned **44 passed, 1 warning** in 1.40 s. The warning concerns GeoPandas importing deprecated `shapely.geos`. No new production code or tests were needed for this experiment.

Shiqi can reproduce the baseline from the script and investigate candidate behavior on further windows. Mahdi can feed the same selected points and `CandidateResult` into HMM/Viterbi when available. Further evaluation should cover multiple segments, peripheral roads and unmatched cases with a common sampling rule. This run completes the requested real-data cleaning-to-baseline integration experiment.

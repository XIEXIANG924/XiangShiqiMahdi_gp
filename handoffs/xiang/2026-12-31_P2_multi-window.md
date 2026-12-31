# Xiang P2 multi-window validation and cleaning sensitivity

Recorded 2026-12-31 CET by Xiang (XIEXIANG924), based on `main` commit `d4211b218dfe89e66b556a4f09fbcfbb0f708b5b`. Branch `experiment/xiang-multi-window` contains the completed experiment and test fix for review.

The real-data check now covers 9,347 fixed observations across two source windows, with 20 vehicles sampled in each window. Under default cleaning, 9,235 observations have a road within 50 m and 112 are unmatched. All eight window/configuration runs completed with their accounting and common-point comparisons passing.

## Cross-platform test correction

`tests/test_ingestion_handoff.py` now compares stationary speeds using `pytest.approx([0, 0], abs=1e-9, rel=0)`. Shiqi reported residual speeds around `2.4e-11 m/s` on macOS. The absolute tolerance covers that numerical residual and still rejects `1e-6 m/s`.

On Windows with Python 3.12.7, the full suite returned **44 passed, 1 warning** in 2.38 s. The warning is GeoPandas' use of deprecated `shapely.geos`. A separate in-memory check replaced geodesic distances below `1e-6 m` with `2.4e-10 m`, then invoked the three existing fixture cases with chunk sizes 1, 4 and 20. All passed. This checks resilience to a tiny residual locally. Native macOS execution remains for a teammate to confirm. Production cleaning behavior is unchanged.

## Fixed inputs and experiment design

The source is Bracciale et al., CRAWDAD roma/taxi, release 2014-07-17, [DOI 10.15783/C7QC7M](https://doi.org/10.15783/C7QC7M). Provenance, the local full-file digest and data-use constraints are documented in [DATA_SOURCES.md](../../docs/DATA_SOURCES.md). Raw latitude/longitude order is normalized to longitude/latitude, WGS84 is assumed, and timestamps are normalized to UTC.

Read physical lines 1–50,000 and 2,000,001–2,050,000 independently. Each window parsed all 50,000 records. Within the fixed inner box `(west=12.45, south=41.88, east=12.53, north=41.93)`, retain vehicle IDs with at least 20 observations, take the first 20 in lexicographic ID order, then take each vehicle's first 300 observations in timestamp/source-line order. Freeze those point IDs before running any cleaning configuration. The windows yield 4,930 and 4,417 selected observations from 86 and 111 eligible vehicles, respectively. Vehicles can overlap across windows.

Clean the entire 50,000-row window before intersecting its retained points with the fixed selection. This retains within-window context for cleaning decisions and prevents the parameters from choosing a different starting population. Selected subsets can contain gaps where observations fall outside the inner box. Reported segment counts and statuses describe the selected observations carrying the full-window segment IDs. They are unsuitable as uninterrupted HMM inputs without handling those selection gaps. Window boundaries also lack full-file context.

All runs reuse the same local OSM GraphML cache from [PR #5's experiment](2026-12-30_P2_real-baseline.md), with SHA-256 `f52751a960f206951efd20ee59e0a8ca90e0ce739824d8382df185f988d1c735`. It contains 7,720 nodes and 14,906 directed edges in EPSG:32633, uses the OSMnx drive filter, and has snapshot `2014-02-28T23:59:59Z`. Roads are © [OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright). The outer road box is `(12.44, 41.87, 12.54, 41.94)`. Historical coverage and differences within February remain potential sources of disagreement.

The default configuration is gap 120 s, speed 55 m/s, retain-and-flag. Each alternative changes one parameter only. `gap_60` lowers the gap to 60 s, `speed_35` lowers speed to 35 m/s, and `drop_55` drops implausible-speed points at 55 m/s. Candidate search stays at 50 m with at most eight directed-edge candidates per point.

## Results

| Window start | Configuration | Retained | Dropped | Selected segments | Matched | Unmatched | Coverage of retained | Coverage of original selection | Mean distance m | P95 distance m |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | default | 4,930 | 0 | 47 | 4,865 | 65 | 98.682% | 98.682% | 6.236 | 14.533 |
| 1 | gap_60 | 4,930 | 0 | 51 | 4,865 | 65 | 98.682% | 98.682% | 6.236 | 14.533 |
| 1 | speed_35 | 4,930 | 0 | 53 | 4,865 | 65 | 98.682% | 98.682% | 6.236 | 14.533 |
| 1 | drop_55 | 4,904 | 26 | 21 | 4,840 | 64 | 98.695% | 98.174% | 6.237 | 14.533 |
| 2,000,001 | default | 4,417 | 0 | 49 | 4,370 | 47 | 98.936% | 98.936% | 5.275 | 13.077 |
| 2,000,001 | gap_60 | 4,417 | 0 | 52 | 4,370 | 47 | 98.936% | 98.936% | 5.275 | 13.077 |
| 2,000,001 | speed_35 | 4,417 | 0 | 59 | 4,370 | 47 | 98.936% | 98.936% | 5.275 | 13.077 |
| 2,000,001 | drop_55 | 4,392 | 25 | 23 | 4,345 | 47 | 98.930% | 98.370% | 5.285 | 13.077 |

Every unmatched observation has reason `no_road_within_radius`. No `outside_network_extent` case occurred in this central-city selection. Distances are conditional on having a candidate and are capped by the 50 m search radius. Ground-truth road assignments are unavailable, so these fractions measure candidate coverage and accuracy remains unmeasured.

Lower gap and speed thresholds increase segmentation. Their point assignments and distance statistics remain identical because the nearest-road method uses each retained coordinate independently. The script explicitly compares road ID, distance, status and reason for every point shared with the default run. All common-point assignments also remain equal in drop mode.

Drop mode removes 51 selected observations across both windows, including 50 previously matched observations and one unmatched observation. Retained-point coverage changes only slightly, while original-population coverage decreases. These results provide no basis to claim improved matching accuracy or choose an optimal cleaning threshold. Drop mode also compares subsequent points with the last retained anchor, which can change further decisions and segment counts.

Under default settings, 3,230 and 2,073 observations reach the eight-candidate cap. Reaching the cap does not establish that extra candidates were discarded, and opposite directions can occupy two places. Candidate-cap sensitivity is a useful follow-up for Shiqi and later HMM evaluation.

## Reproduction and evidence

The [script](p2_multi_window.py) emits [aggregate JSON](2026-12-31_P2_multi-window-results.json), including full-window cleaning audits, selected-population outcomes, segment statuses, unmatched reasons, candidate-cap counts and dependency versions. The output excludes vehicle IDs, point IDs, timestamps and positions.

From a Python 3.12 environment with this repository installed and the P2 road cache available

```powershell
python -m pip install -e ".[dev,osm]"
python -m pytest -q
python handoffs/xiang/p2_multi_window.py --data-dir ../data --network cache/p2-real-baseline/rome-central-20140228.graphml --output outputs/p2-multi-window.json
```

Use the dependency versions in the JSON to reproduce this environment. Create the road cache using the [single-segment script](p2_real_baseline.py) if needed. That script downloads the historical roads on its first run.

The actual Windows launcher used the existing P1 virtual environment and appended the user's site-packages for road dependencies, as in PR #5

```powershell
@'
import runpy, sys, site
sys.path[:0] = ['src', 'handoffs/xiang']
sys.path.append(site.getusersitepackages())
import pytest
result = pytest.main(['-q'])
if result:
    raise SystemExit(result)
sys.argv = ['p2_multi_window.py', '--data-dir', '../data', '--network', 'cache/p2-real-baseline/rome-central-20140228.graphml', '--output', 'handoffs/xiang/2026-12-31_P2_multi-window-results.json']
runpy.run_path('handoffs/xiang/p2_multi_window.py', run_name='__main__')
'@ | & ..\XiangShiqiMahdi_gp\.venv\p1\Scripts\python.exe -
```

Assertions checked parsed/rejected accounting, full-window and selected-population drop accounting, output point identity and ordering, unique point IDs, candidate limits, distance bounds, explicit unmatched reasons, and equality of assignments on points shared with the default run. All eight runs passed. `git diff --check` also passed.

During PR #6 review on 2026-12-31, the full suite again returned 44 passed with the same dependency warning. All eight real-data runs were repeated using the cached roads, writing to `outputs/pr6-review.json`. A complete parsed-JSON equality check against the committed results passed, including every aggregate field and environment version.

Sampling is deterministic and favors early lexicographic vehicle IDs and central-city observations. The two line windows can cover overlapping times and vehicles. Results characterize these selected windows and require broader sampling and truth data for general performance claims. The current provisional cleaning defaults remain suitable for further integration testing. Mahdi's HMM implementation and continuity-aware evaluation remain pending in the repository.

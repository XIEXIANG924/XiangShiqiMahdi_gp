# Phase 1 Rome Taxi cleaning experiment

- Date: 2026-12-06 CET
- Owner: Xiang Xie (`XIEXIANG924`)
- Branch: `feature/xiang-data-cleaning`
- Implementation and local validation complete. Peer review pending.
- Original base: Phase 0 branch at `ad6a4d9`. [PR #2](https://github.com/XIEXIANG924/XiangShiqiMahdi_gp/pull/2) merged P1 into that branch on 2026-12-06. See the [integration handoff](2026-12-12_P2_ingestion-integration-prep.md) for the follow-up toward `main`.

## Scope

Read the physical-line prefix of an approved local Rome Taxi file, normalize coordinates and timestamps, and compare the retained observations under two cleaning policies. Road candidates, map matching and position accuracy against reference coordinates are outside this module.

## Interface

- `read_rome_taxi(path, max_rows=...)` returns `IngestionResult(points, audit, lines_read)`. `points` is a pandas DataFrame sorted by vehicle, UTC timestamp and source line. `audit` gives rejected line IDs and reasons. The materialized reader requires an explicit row limit. For longer reads, use `iter_rome_taxi(path, chunk_size=4096)` and partition the output by vehicle before segmenting. The iterator yields source-ordered chunks and does not infer a trajectory break at a chunk boundary.
- `segment_and_clean(points, CleaningConfig(...))` returns `CleaningResult(points, audit)`. Each retained point has stable `point_id` and `segment_id`, a start reason when applicable, step elapsed seconds, distance in metres, speed in metres per second and an `is_flagged` indicator. Start-of-segment step metrics are missing by design. The audit records splits, speed flags or drops, and dropped duplicate timestamps.
- Pandas provides the table types. `pyproj.Geod` computes WGS84 ellipsoidal distances with longitude first. There is no map or network dependency.

## Reproduce

From the repository root in an activated Python 3.12 environment:

```powershell
python -m pip install -e ".[dev]"
python -m pytest -q -W error
$env:GPSREFINE_DATA_DIR = "<directory that contains taxi_february.txt>"
python handoffs/xiang/p1_sample_audit.py --max-rows 50000 --speed-action flag
python handoffs/xiang/p1_sample_audit.py --max-rows 50000 --speed-action drop
```

The example emits aggregate JSON only. No raw points, IDs, source row links or trajectory outputs are saved by the example. See [the data source and citation](../../docs/DATA_SOURCES.md).

## Policies used

The raw file stores latitude then longitude. A broad Rome-area sanity box identifies obviously out-of-area values. Rows whose swapped coordinates alone fit are quarantined. No automatic axis swap occurs. Coordinates are treated as WGS84 for calculation, consistent with the engineering assumption in the data audit. The historic source datum is unverified. Offset-aware timestamps convert to UTC.

The cleaner keeps the earliest source line at each vehicle and UTC timestamp. It starts a new segment on a gap greater than 120 seconds. A within-gap step faster than 55 metres per second triggers either a retained flag and new segment, or a drop. In drop mode the next comparison uses the last retained point, so a sequence can trigger more drops than flags in the default mode. No smoothing is applied. Static positions and turns are allowed. The thresholds are provisional. A fast step can also reflect a sampling problem or a shift in the recorded stream.

## Observed result

Input: the first 50,000 physical lines of the locally audited Rome Taxi archive member. Parser rejections and duplicate-time drops were both zero in this prefix.

| Measure | Retain and flag | Drop |
|---|---:|---:|
| Parsed observations | 50,000 | 50,000 |
| Retained observations | 50,000 | 49,534 |
| Vehicles with retained points | 96 | 96 |
| Time-gap splits | 28 | 28 |
| Fast-step flags | 345 | 0 |
| Fast-step drops | 0 | 466 |
| Segments | 469 | 124 |
| Single-point segments | 85 | 2 |
| Parsing time on this workstation | 0.291 s | 0.290 s |
| Cleaning time on this workstation | 0.422 s | 0.418 s |

The script checked row accounting and that observed step counts equal retained points minus segment starts. Both modes passed those checks. This is a raw-file prefix and the final segment per vehicle may end at the sample cutoff. The one-off timings came from concurrent runs on the same workstation. The counts measure rule outcomes and have no ground-truth error interpretation.

## Verification and next owner

- Python 3.12.7, pandas 2.3.0, pyproj 3.7.2 and pytest 7.4.4 in a fresh virtual environment. Installed dev dependencies and the editable package, then ran `python -m pip check` with no broken requirements.
- `python -m pytest -q -W error tests/test_io_cleaning.py`: 18 passed. Full suite: 20 passed. Synthetic coverage includes original field order, swapped axes, offsets, malformed records, chunk bounds, duplicate timestamps, nanosecond steps, long gaps, stops, turns and both speed treatments.
- Shiqi can consume `CleaningResult.points` grouped by `segment_id`. Mahdi should retain single-point segments in the eligibility report and avoid joining transitions across segment boundaries. The team should review the thresholds and draft API before integration.

## Review checklist

- [x] Local source, tests and reproducible aggregate example present
- [x] Synthetic tests and bounded real-data experiment run
- [x] No real records or external data files included
- [ ] Teammate confirms the interface and thresholds

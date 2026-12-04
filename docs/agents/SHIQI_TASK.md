# Shiqi independent implementation brief

Work after the Phase 0 review. Use branch `feature/shiqi-road-candidates` from the reviewed `main`.

## Objective

Build a reproducible drive-network input, projected road candidates and a nearest-road baseline. Test without HMM or a network request. Read [data sources](../DATA_SOURCES.md) and [the contract](../API_CONTRACT.md).

## Owned files

`src/gpsrefine/roads.py`, `src/gpsrefine/candidates.py`, `src/gpsrefine/baseline.py`, `tests/test_candidates.py`, invented graph fixtures and `handoffs/shiqi/`. Coordinate changes to the common API and dependencies. Leave ingestion, cleaning, HMM, metrics and their tests to their owners.

## Build and validate

- Use Xiang's canonical observations or a synthetic equivalent. Confirm road extent, OSM source, snapshot, filters and attribution. Cache extracted data outside Git with provenance. Declare output CRS and distance units.
- Use a directed multigraph and stable edge IDs including key. Expose metric snapped positions, along-edge offsets, ranks and distances. Enforce deterministic ordering, search bounds and explicit no-candidate outcomes. Supply a documented shared distance-based emission score interface for Mahdi.
- Provide a nearest-road result that preserves original point IDs and failure records. Use the same candidate set and residual definition as HMM. Explain what happens at parallel roads, junctions and study area boundaries.
- Add a small invented directed graph. Cover search caps, ties, no candidate, parallel roads, junctions and wrong CRS without downloading OSM. Run `python -m pip install -e ".[dev]"`, `python -m pytest -q tests/test_candidates.py` and `python -m pytest -q`. Document any manual network fetch separately.

## PR acceptance

The baseline runs without HMM, tests pass offline and candidate schema is usable independently. Add `handoffs/shiqi/YYYY-MM-DD_P1_road-candidates.md` from the [template](../../handoffs/TEMPLATE.md). Record actual commands, expected config, OSM caveats and downstream inputs. Commit and push your branch, open a PR linking the handoff and request a teammate's review. Repeat each phase.

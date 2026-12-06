# Xiang independent implementation brief

Work after the Phase 0 review. Use branch `feature/xiang-data-cleaning` from the reviewed `main`.

## Objective

Implement bounded input parsing, trajectory segmentation and auditable GPS cleaning. Read [data sources](../DATA_SOURCES.md) and [the contract](../API_CONTRACT.md).

## Owned files

`src/gpsrefine/io.py`, `src/gpsrefine/trajectory.py`, `src/gpsrefine/cleaning.py`, `tests/test_io_cleaning.py`, invented fixtures named for this module, and `handoffs/xiang/`. Coordinate review before changing shared configuration or the API. Leave `roads.py`, `candidates.py`, `baseline.py`, `hmm.py`, `metrics.py` and their tests to their owners.

## Build and validate

- Parse semicolon records in bounded buffers. Preserve source line and vehicle ID; normalize offset-aware timestamps to UTC and raw latitude/longitude into canonical columns. Surface invalid input through an audit.
- Use deterministic ordering and documented duplicate handling. Split on configured time gaps and clear breaks. Report distance in metres and speed in metres per second. Separate flagged from dropped points. Preserve genuine stops and turns.
- Provide stable point and segment IDs, reasoned audit rows and a short local run example using `GPSREFINE_DATA_DIR`.
- Include invented tests for axis mistakes, timestamp duplicates, zero movement, speed jumps, long gaps, malformed input and deterministic IDs. Run `python -m pip install -e ".[dev]"`, `python -m pytest -q tests/test_io_cleaning.py` and `python -m pytest -q`. Run a bounded external-data check locally and summarize safe aggregates only.

## PR acceptance

The example produces contract-compatible observations for the other modules. Add `handoffs/xiang/YYYY-MM-DD_P1_gps-cleaning.md` from the [template](../../handoffs/TEMPLATE.md) with actual checks and limitations. Commit your changes and handoff, push your branch, open a PR citing the handoff and request teammate review. Repeat the handoff cycle for each subsequent phase.

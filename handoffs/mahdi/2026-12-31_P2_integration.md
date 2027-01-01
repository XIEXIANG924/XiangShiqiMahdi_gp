# P2 · Integrating ingestion, candidates and matching

- Date (CET) 2026-12-31
- Owner Mohammadmahdi Najafi (@mmNajafi)
- Branch `feature/mahdi-hmm-evaluation`. Local P1 commit `8bcee2d`. Public SHA and PR pending.
- Status complete for offline integration. Real-road comparison tracked in P3.

## Objective and scope

Check that the two matchers consume one candidate search, preserve all observations and respect the same cleaned segment boundaries.

## Code and interface changes

`tests/test_hmm_metrics.py` now reads the team fixtures, constructs Shiqi's keyed graph (including the bent edge), passes Xiang's retained points into both matchers, and checks identifiers, order and denominators. An independent junction test covers a legal turn. A 400-observation sequence exercises log scoring and backtracking. No shared implementation or installation change.

## Data and assumptions

Xiang's nine invented records and Shiqi's toy network are repository fixtures. The reader handles latitude first and produces longitude first, WGS84 and UTC. Network offsets are EPSG:32633 metres. No private records in Git.

## How to run and evidence

Using the P1 environment, `python -m pytest -q tests/test_hmm_metrics.py --tb=short` passed 31 tests and `python -m pytest -q --tb=short` passed 75. Both methods snapped 3/7 retained observations. Four segments produced three possible within-segment steps. Two steps had a missing endpoint, leaving one evaluable step. The candidate table was unchanged.

## Next owner and review

Xiang can check exclusions and segment boundaries. Shiqi can verify the turn direction and offset convention. A singleton with a successful snap counts toward coverage, never toward transitions. The baseline uses matched for such segments, HMM uses too_short. Compare point coverage and pair counts directly.

- [x] Offline integration test and documentation included
- [x] Minimal example verified locally
- [ ] Pushed and linked in a reviewed PR

# P1 · Directed HMM and evaluation

- Date (CET) 2026-12-31
- Owner Mohammadmahdi Najafi (@mmNajafi)
- Branch `feature/mahdi-hmm-evaluation` based on the verified main ZIP at `2fa4412`. Local archive history must stay local. The publication commit and PR are pending.
- Status complete locally, awaiting team review.

## Objective and scope

Test whether scoring a sequence can avoid a jump to a nearby disconnected road. The implementation uses Shiqi's Gaussian log score, Xiang's geodesic distance and our own directed routing, dynamic programming and backtracking. The tests and code were developed with AI assistance. Mahdi should reproduce the checks and review the reasoning before submission.

## Code and interface changes

- `src/gpsrefine/hmm.py` adds `match_hmm(segment, candidates, graph, config=HMMConfig())` and `Router.route`. Supply ordered cleaned WGS84 observations, the shared CandidateResult and the prepared EPSG:32633 MultiDiGraph. The returned MatchResult uses the baseline's columns and point order.
- Use projected length_m and offset_m on directed (u, v, key) edges. The local search cap is 1,000 m, including partial edges. A topology check on misses separates impossible routes from paths beyond the cap. Equal scores prefer the lower candidate rank at the last differing time.
- A zero-candidate point stays unmatched. A missing search record is an input error. If every reachable prefix fails, decode the completed block, restart and record the reason. A lone successful snap has segment status too_short. A restart makes a segment partial even if every point matched.
- `src/gpsrefine/metrics.py` adds `evaluate` and `common_residuals`. Count adjacent within-segment pairs with two matches, including failed routes, in the continuity denominator. Also report all-pair connectivity and point coverage. Empty denominators yield null. Pass the same route cap to both evaluations.
- No changes to upstream APIs or dependencies.

## Data and assumptions

Invented input only in `tests/fixtures/mahdi/parallel.json`. No taxi data or road cache included. The parameters are illustrative. With beta 20 m, each 20 m of absolute route discrepancy costs one log unit. The Gaussian scale is the team's 10 m default. These are scores for ranking paths, not calibrated posterior probabilities.

## How to run and evidence

From the repository root with Python 3.12, install with `python -m pip install -e ".[dev]"`. Direct installation initially failed on DNS and an invalid temporary build path. Used a project-local temporary directory and local wheels for `python -m pip install -e ".[dev,osm]"`. Python 3.12.9, pandas 2.3.3, NetworkX 3.5, pytest 8.4.2. `python -m pip check` passed.

- Before source changes, `python -m pytest -q` passed 44 tests.
- `python -m pytest -q tests/test_hmm_metrics.py --tb=short` passed 28 tests.
- `python -m pytest -q --tb=short` passed 72 tests.
- The three-point fixture gave 0/2 connected steps for nearest and 2/2 for HMM. Exhaustive scoring of 16 four-point paths agreed at three beta values. No real-data accuracy claim.

## Next owner and review

Xiang and Shiqi can review the reason strings, singleton policy and default cap. Please check the directed routing assumptions, especially direction ties on two-way roads. Road turn restrictions, timing constraints and calibration are outside this model.

- [x] Source, synthetic tests and documentation included
- [x] Minimal offline check available
- [ ] Pushed under the owner's GitHub identity
- [ ] PR links this handoff and verification commands

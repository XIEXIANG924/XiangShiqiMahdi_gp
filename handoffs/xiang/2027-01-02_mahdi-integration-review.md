# Review of Mahdi's HMM integration

Xiang, 2027-01-02 CET. Reviewed [PR #7](https://github.com/XIEXIANG924/XiangShiqiMahdi_gp/pull/7) at `2a323d2e0f49153880b51d0975610a03420e2ac4`, based on `main` at `2fa4412d9da2bd9adb125270e1a617ee69aada2d`. No blocking issue was found in the reviewed integration, experiment results or tests.

## Code review

Checked fixed-ID selection against Xiang's earlier experiment, full-window cleaning before selection, preservation of cleaning boundaries and additional breaks after spatially omitted retained observations. These breaks prevent evaluation from bridging omitted observations. Drop mode continues to use the cleaner's retained-anchor behavior.

Checked directed partial-edge routing, backwards travel along one edge through a legal return path, projected `length_m` weights, the inclusive 1,000 m limit, and explicit distinction between unreachable and over-limit routes. Viterbi uses log scores and backtracking, preserves dead states within a block, and restarts explicitly when every predecessor fails. Tests include an exhaustive 16-path oracle, missing candidates, route limits, legal turns, stops, singletons and long sequences.

Checked metric denominators and shared candidate inputs. Coverage includes every eligible observation. Continuity excludes pairs with a missing endpoint from its two-match denominator and also reports connected steps over all adjacent pairs. A restart is not counted as connected. Point-to-road residuals are distinguished from synthetic reference-position errors. The Rome report explains the evaluation's dependence on the decoder's route cap and the absence of turn restrictions and travel-time feasibility.

## Independent reproduction

Used the authorized local Rome Taxi file and Xiang's exact historical GraphML, SHA-256 `f52751a960f206951efd20ee59e0a8ca90e0ce739824d8382df185f988d1c735`. Ran `experiments.compare.run(..., sensitivity=True)`, covering the continuous 300-point case plus all eight multi-window/configuration combinations. Output remained local at `outputs/xiang-review-rome.json`.

The entire parsed JSON matched Mahdi's committed `2027-01-01_P3_rome.json` after excluding only `elapsed_s`, `points_per_s`, `python` and dependency `versions`. All sampling, network hash, count, residual and continuity fields matched exactly. Python was 3.12.7 in this review, compared with 3.12.9 in Mahdi's record. Timing was not required to match. The synthetic experiment's complete result matched its committed JSON exactly.

| Check | Result |
|---|---|
| Continuous case | Both matched 300/300. Connected pairs were 292/299 nearest and 298/299 HMM. |
| Two default populations | Both matched 9,235/9,347. Connected pairs were 8,707/9,111 nearest and 9,032/9,111 HMM. |
| All eight paired runs | Every non-timing, non-environment JSON field reproduced exactly. |
| Synthetic positions | Complete result reproduced, including nearest RMSE 10.16 m and HMM RMSE 7.89 m. |
| Full test suite | 80 passed in 0.69 s after experiment imports. |
| Diff whitespace | `git diff origin/main...HEAD --check` passed. |
| Committed notebook | 11 cells, zero persisted outputs. |

The earlier fresh-process suite in this review workspace also passed all 80 tests with one GeoPandas/Shapely deprecation warning. The combined run imports those dependencies before pytest starts, so that warning is absent from its pytest summary. Native macOS, a fresh dependency installation and notebook execution were not repeated in this review. Mahdi's handoff separately records his wheel-installation and notebook checks.

The launcher used the existing P1 virtual environment, prepended `src` and the repository root to `sys.path`, and appended the user's site-packages for road dependencies, following Xiang's earlier setup. With the package and OSM dependencies installed, the corresponding experiment entry points are

```powershell
python -m experiments.compare --data-dir ../data --network ../gpsrefine-real-baseline/cache/p2-real-baseline/rome-central-20140228.graphml --sensitivity --output outputs/rome-review.json
python -m experiments.synthetic --output outputs/synthetic-review.json
python -m pytest -q
```

Choose unused output filenames. Raw observations, per-point matches, private identifiers and road caches remain local. The evidence supports merging the implemented pipeline. Rome matching accuracy and generalization remain unverified without reference routes and broader evaluation.

# P3 | Directed continuity in Rome

Mohammadmahdi Najafi (@mmNajafi) · 1 January 2027 · `feature/mahdi-hmm-evaluation` · based on [main at 2fa4412](https://github.com/XIEXIANG924/XiangShiqiMahdi_gp/commit/2fa4412d9da2bd9adb125270e1a617ee69aada2d)

**Result.** On the continuous trip, HMM reduced the number of steps exceeding 1 km from seven to one. Mean distance from the observations to the chosen roads increased by 3.97 m. On the larger default samples HMM connected 325 more pairs, again with a higher residual. The Rome data have no verified route labels. These measures describe the trade-off between continuity and proximity.

[Run the experiments](../../experiments/README.md) · [Notebook](../../examples/quickstart.ipynb) · [Rome aggregates](2027-01-01_P3_rome.json) · [Synthetic aggregates](2027-01-01_P3_synthetic.json)

## 1. Continuous integration case

Reproduced [Xiang's P2 baseline](../xiang/2026-12-30_P2_real-baseline.md) with his exact GraphML. Of 113 eligible segments in the first 50,000 lines, select the longest wholly inside the inner box, break length ties by segment ID and take the first 300 observations. One flagged fix is retained. The methods share 1,798 candidate rows. Each point has up to eight directed candidates within 50 m.

| Measure | Nearest | HMM |
|---|---:|---:|
| Matched points | 300/300 | 300/300 |
| Connected steps | 292/299 (97.66%) | 298/299 (99.67%) |
| Over the route limit | 7 | 1 |
| No directed path | 0 | 0 |
| Mean / median residual (m) | 6.34 / 4.07 | 10.31 / 7.75 |
| 95th percentile residual (m) | 21.48 | 24.94 |
| Matcher time (s) | 0.196 | 0.526 |

The chosen directed edge differed at 162 fixes. A change of edge ID can simply reverse the direction on a two-way road. The HMM restarted once, giving the segment a partial status despite matching every point. Neither matcher bridges that failed step in the continuity count.

## 2. Two fixed samples

Reused [the P2 selection](../xiang/2026-12-31_P2_multi-window.md). Each window spans 50,000 source lines starting at 1 or 2,000,001. Inside the box (12.45, 41.88, 12.53, 41.93) in west, south, east, north order, take the first 20 lexicographically sorted vehicles with at least 20 fixes and up to 300 fixes per vehicle. Freeze the IDs before cleaning the full window. In the retained chronological sequence start a new run after each omitted observation and preserve every cleaning boundary. Drops use the cleaner's retained-anchor policy. Process windows independently.

| Window | Cleaner | Matched / retained | Extra splits | Nearest connected | HMM connected |
|---|---|---:|---:|---:|---:|
| 1 | Default | 4,865 / 4,930 | 6 | 4,595 / 4,803 | 4,787 / 4,803 |
| 1 | Gap 60 s | 4,865 / 4,930 | 6 | 4,593 / 4,799 | 4,783 / 4,799 |
| 1 | Speed 35 m/s | 4,865 / 4,930 | 6 | 4,591 / 4,797 | 4,781 / 4,797 |
| 1 | Drop above 55 m/s | 4,840 / 4,904 | 9 | 4,588 / 4,801 | 4,781 / 4,801 |
| 2 | Default | 4,370 / 4,417 | 2 | 4,112 / 4,308 | 4,245 / 4,308 |
| 2 | Gap 60 s | 4,370 / 4,417 | 1 | 4,110 / 4,306 | 4,243 / 4,306 |
| 2 | Speed 35 m/s | 4,370 / 4,417 | 2 | 4,103 / 4,298 | 4,235 / 4,298 |
| 2 | Drop above 55 m/s | 4,345 / 4,392 | 2 | 4,112 / 4,309 | 4,245 / 4,309 |

**Default totals.** Both matched 9,235 of 9,347 observations. The extra eight splits produced 104 runs with 9,243 adjacent pairs. Exclude 132 pairs with a missing endpoint from the two-match denominator. Of the remaining 9,111, nearest connected 8,707 (95.57%) and HMM connected 9,032 (99.13%). Over all 9,243 pairs the numerators stay the same. Nearest had 29 unreachable and 375 over-limit routes. HMM had 2 unreachable and 77 over-limit routes. Pooled mean residual rose from 5.78 to 8.17 m. Matcher-only times summed to 3.55 and 6.64 s respectively. These are single measurements excluding preparation, candidate generation and evaluation.

The continuous case is reported separately because it may overlap the fixed selection. The sampled windows can include the same vehicles. The city-centre filter and ID order limit generalisation. Default cleaning splits gaps above 120 s and flags speeds above 55 m/s. HMM uses a Gaussian distance scale of 10 m, route mismatch scale of 20 m and a 1,000 m limit including partial edges. The continuity test uses that same limit, so it favours a decoder designed to respect it. The model omits turn restrictions and travel-time feasibility. The experiment does not establish a correct route or an optimal threshold.

## 3. Known positions on invented roads

Seed 44 generates 20 eastbound trips of 20 observations, 30 m apart at 5 s intervals, alternating between two unconnected parallel roads separated by 20 m. Independent zero-mean Gaussian noise has an 8 m standard deviation on each axis. Score all 400 fixes against known projected positions using Euclidean distance.

| Estimate | Mean error (m) | RMSE (m) | P95 (m) |
|---|---:|---:|---:|
| Noisy input | 9.79 | 11.23 | 19.23 |
| Nearest | 7.73 | 10.16 | 21.33 |
| HMM | 6.20 | 7.89 | 15.45 |

The difference is specific to this geometry, seed and noise model. No conclusion about Rome positioning accuracy follows from it.

## Reproduction and review

- Python 3.12.9 on Windows. Dependency versions and network hash are in the Rome JSON. The shared input has 7,720 nodes and 14,906 directed edges in EPSG:32633. The taxi file matched the [documented digest](../../docs/DATA_SOURCES.md). UTC times use the supplied offsets. WGS84 is assumed, with latitude first on input.
- Ran `python -m pip check`, `python -m pytest -q tests/test_hmm_metrics.py tests/test_experiments.py` (36 passed) and `python -m pytest -q` (80 passed). All 80 also passed using a clean wheel installation with existing dependencies.
- Validated the notebook with nbformat and executed the cells in IPython in both modes. The optional run matched every default measure except timing. The standalone Jupyter kernel could not open its local socket in the test environment.
- Ran both original P2 scripts against the shared GraphML and the paired experiment with `--sensitivity`. Rechecked the eight paired runs with an independently reconstructed cache. Non-timing results agreed. Only aggregate values and invented fixtures are included.
- Reviewed [PR #6](https://github.com/XIEXIANG924/XiangShiqiMahdi_gp/pull/6) from the merged code and patch. The absolute stop-speed tolerance is confined to the fixture and preserves production logic. All eight P2 JSON runs reproduced exactly apart from dependency versions. The spatial filter can omit intermediate fixes within a cleaned segment. Counting those new adjacencies would test a route across an unobserved excursion. The extra splits above and a regression test address that issue in the HMM comparison.

**Review requested.** Xiang can check the fixed population and re-entry splits. Shiqi can check direction ties and the route cap. The team should review these choices before merging. Implementation and verification used AI assistance.

Bracciale et al., [CRAWDAD roma/taxi](https://doi.org/10.15783/C7QC7M), release 2014-07-17. Roads © [OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright), OSMnx drive graph at 2014-02-28T23:59:59Z. Historical mapping can be incomplete or differ from the date of travel.

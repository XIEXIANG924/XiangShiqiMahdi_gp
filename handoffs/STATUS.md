# Team handoff status

Updated 2026-12-31 CET. P0 was merged into `main` in [PR #1](https://github.com/XIEXIANG924/XiangShiqiMahdi_gp/pull/1). Xiang's P1 reached `main` through [PR #3](https://github.com/XIEXIANG924/XiangShiqiMahdi_gp/pull/3), after PR #2 merged into the P0 branch. Shiqi's P1 merged through PR #4. The real-data cleaning-to-baseline experiment merged through PR #5.

| Member | Phase / feature | Branch | Progress | Evidence |
|---|---|---|---|---|
| Xiang | P1 cleaning and P2 real-data integration | `main` | Ingestion, cleaning, baseline integration and float-assertion correction complete. All eight runs on 9,347 fixed observations reproduced exactly during PR #6 review. | [PR #3](https://github.com/XIEXIANG924/XiangShiqiMahdi_gp/pull/3), [PR #5](https://github.com/XIEXIANG924/XiangShiqiMahdi_gp/pull/5), [PR #6](https://github.com/XIEXIANG924/XiangShiqiMahdi_gp/pull/6), [multi-window results and verification](xiang/2026-12-31_P2_multi-window.md) |
| Shiqi | P1 road candidates and baseline | `main` | P1 merged. Real-data integration verified through Xiang's P2 experiments. | [P1 handoff](shiqi/2026-12-27_P1_road-candidates.md), [PR #4](https://github.com/XIEXIANG924/XiangShiqiMahdi_gp/pull/4), [first real-data experiment](xiang/2026-12-30_P2_real-baseline.md) |
| Mahdi | P1 HMM and metrics | `feature/mahdi-hmm-evaluation` | No repository update recorded | None |

The follow-up suite passes all 44 tests on Windows. The reported tiny stationary-speed residual is covered by an explicit absolute tolerance and a local perturbation check. Native macOS confirmation remains pending. Candidate coverage on the fixed default populations is 98.682% and 98.936%. HMM integration, road-assignment ground truth and continuity-aware evaluation remain outstanding.

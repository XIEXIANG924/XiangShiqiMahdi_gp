# Proposed task division

| Contributor | Files | Inputs and dependencies | Phase acceptance |
|---|---|---|---|
| Xiang | `src/gpsrefine/io.py`, `trajectory.py`, `cleaning.py`; `tests/test_io_cleaning.py` | Rome Taxi file, canonical WGS84 and UTC schema | A bounded local slice normalizes correctly. Tests cover reversed input order, duplicate time, stops, jumps and long gaps. Flags and removed rows are auditable. |
| Shiqi | `src/gpsrefine/roads.py`, `candidates.py`, `baseline.py`; `tests/test_candidates.py` | Normalized Xiang segments, fixed study area and road CRS | An offline synthetic network yields deterministic candidates and nearest-road matches. Tests cover ties, no candidate, parallel roads, junctions and wrong CRS. |
| Mahdi | `src/gpsrefine/hmm.py`, `metrics.py`; `tests/test_hmm_metrics.py`, `experiments/`, `examples/quickstart.ipynb` | Xiang segments and Shiqi candidates, snapping and route-distance contract | Synthetic Viterbi paths and failure cases match expectation. Metrics use stated denominators. A clean run compares HMM and baseline with a repeatable config. |

Xiang coordinates proposed contract changes. Shiqi and Mahdi can start with invented fixtures while upstream implementations are under review. Each contributor authors meaningful Python code, tests, documentation and their own commits. Each one reviews at least one teammate's PR and can explain the complete flow.

Repository contributions identify Xiang as `XIEXIANG924`, Shiqi as `Shiqi-H`, and Mahdi as `mmNajafi`. All three have substantive module and test commits in `main`.

The independent implementation briefs in [agents](agents/) start after the Phase 0 review.

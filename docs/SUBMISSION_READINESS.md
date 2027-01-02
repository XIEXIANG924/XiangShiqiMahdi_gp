# Submission readiness

Checked 2027-01-02 against integrated `main` at `5bd2e8c3ea506d0e02d789cbb442dd7247a5def5`. Xiang selected 10 January 2027 as the early-submission target. The review uses the repository's project brief and scope. No official final-submission instructions were available in the workspace.

## Completed technical deliverables

| Deliverable | Evidence |
|---|---|
| Bounded parsing, UTC/WGS84 normalization, auditable cleaning and segmentation | Implemented modules, invented fixtures, real-window audit and tests |
| Directed roads, candidate search and nearest-road baseline | Integrated Shiqi modules, deterministic offline tests and real-data results |
| HMM/Viterbi and evaluation | PR #7 merged. Directed partial-edge routing, restarts and explicit denominators covered by tests. |
| Reproducible experiments | Continuous 300-point case, eight paired window/configuration runs and 400 known synthetic positions independently reproduced. See [review](../handoffs/xiang/2027-01-02_mahdi-integration-review.md). |
| Clean installation | New Python 3.12.7 Windows virtual environment, user site disabled, regular wheel installation. Imported package path is inside that environment's site-packages. |
| Dependency consistency | `python -m pip check` returned `No broken requirements found`. |
| Tests against installed package | 80 tests and 8 pytest subtests passed in 13.15 s. |
| Synthetic example in clean environment | Completed through `python -m experiments.synthetic`. Reference statistics agree within absolute tolerance 1e-8. |
| Offline demonstration | `nbconvert --execute` completed using a separate Jupyter kernel. Executed notebook is retained locally. |
| Optional Rome notebook | A local copy with `RUN_ROME=True` completed the continuous case and two default windows through `nbconvert`, exit code 0. All five code cells executed without errors. |
| Documentation | README and test guide updated. API document describes the implemented 0.1.0 interfaces and defaults. |
| Contributions | Main includes substantive module and test commits by Xiang, Shiqi and Mahdi. Commit authorship was inspected. |
| Data handling | Tracked files contain aggregate experiments and invented fixtures. The committed notebook has zero outputs. Local trajectories, GraphML and executed notebooks are ignored. |

## Reproduce the tested environment

From a fresh checkout, use Python 3.12. The dependency snapshot records the versions tested on Windows. It supplies versions for tests, OSM support and the notebook. Platform portability remains subject to installation and testing on the target system.

```powershell
python -m venv .venv/submission
.venv/submission/Scripts/python -m pip install -r requirements-tested.txt
.venv/submission/Scripts/python -m pip install ".[dev,osm]"
.venv/submission/Scripts/python -m pip check
.venv/submission/Scripts/python -m pytest -q
.venv/submission/Scripts/python -m experiments.synthetic --output outputs/submission-synthetic.json
.venv/submission/Scripts/python -m nbconvert --to notebook --execute examples/quickstart.ipynb --output-dir outputs --output submission-executed.ipynb --ExecutePreprocessor.timeout=180
```

The audit first installed `.[dev,osm]` plus `matplotlib nbconvert ipykernel nbformat` into the empty environment, then recorded its resolved dependencies in [requirements-tested.txt](../requirements-tested.txt). On macOS/Linux replace the Windows interpreter path with `.venv/submission/bin/python`. Use unused output paths for experiment commands.

Real-data execution requires the authorized local taxi file and historical GraphML. Paths and commands are in [experiments/README.md](../experiments/README.md). Their absence does not prevent the synthetic notebook and offline tests from running. Keep executed notebooks local, especially when real-data mode is enabled.

The Windows Jupyter execution emitted runtime notices about its event-loop fallback and kernel profile/transport configuration. They did not prevent the offline notebook from completing. This audit used the normal kernel execution path rather than the earlier in-process fallback.

Optional real-data mode was first executed through `NotebookClient`. All cells completed and its output file was valid, but that launcher returned exit code 1 without a cell error. The same mode was then rerun through the standard `nbconvert` CLI and exited 0. Its local output is `outputs/submission-rome-cli.ipynb`. Only the local copy enables real data and resolves the repository path for execution from the outputs directory. The committed notebook stays offline by default and has zero persisted outputs.

## Remaining before actual submission

1. **Course instructions and exam session** — Xiang/team must confirm the submission channel, requested files or repository link, official cutoff and chosen examination session. The 10 January date is the team's target. Earlier references to a nine-day rule and February dates remain conditional until checked against current course instructions.
2. **Member understanding and final review** — Each member should verify their contribution and be ready to explain the entire pipeline, thresholds, failure cases and limitations. Shiqi can specifically confirm directed-road assumptions and the route cap. Repository evidence cannot establish a person's oral readiness.
3. **Target-platform confirmation** — Native macOS testing remains unverified. The stationary-speed tolerance and Windows tests pass. Obtain a teammate's macOS run if that platform will be used for assessment.
4. **Final commit and delivery** — Agree the reviewed commit after final corrections, submit through the confirmed channel and retain acknowledgement. This audit does not send the project to the course or declare a final release.

## Limits to retain in the submission

Rome has no verified route truth in this project. Report candidate coverage, road residuals and directed continuity with their denominators. The continuity criterion uses the decoder's route cap, and the model omits turn restrictions and travel-time feasibility. Synthetic position-error improvement applies to its stated geometry and noise model. The fixed central-city sample and historical OSM coverage limit generalization.

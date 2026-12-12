# GPSRefine

GPSRefine is a coursework project for Politecnico di Milano's 061938 Geospatial Processing course. It will compare a nearest-road baseline and an HMM map matcher on cleaned vehicle GPS trajectories. The Xiang Phase 1 branch implements input parsing, trajectory segmentation and auditable GPS cleaning. The matcher interfaces remain proposals for peer review.

## Install and test

Use Python 3.12. From the repository root:

```sh
python -m venv .venv
# Activate .venv for your shell.
python -m pip install -e ".[dev]"
python -m pytest -q
```

The tests exercise package installation, synthetic input and the ingestion and cleaning policies. The road and matching modules and demonstration notebook are scheduled for later phases.

For local Rome Taxi experiments, set `GPSREFINE_DATA_DIR` to an external directory containing `taxi_february.txt`. Data setup, citation and usage terms are in [Data sources](docs/DATA_SOURCES.md). Run the [bounded local experiment](handoffs/xiang/2026-12-06_P1_gps-cleaning.md) for an aggregate-only example. The [offline integration fixture and sensitivity checks](handoffs/xiang/2026-12-12_P2_ingestion-integration-prep.md) document inputs for downstream modules.

## Team and interfaces

| Contributor | Python module ownership | Task brief |
|---|---|---|
| Xiang | Ingestion, trajectory segmentation and cleaning | [Xiang task](docs/agents/XIANG_TASK.md) |
| Shiqi | Road network, candidates and nearest-road baseline | [Shiqi task](docs/agents/SHIQI_TASK.md) |
| Mahdi | HMM, metrics and experiment notebook | [Mahdi task](docs/agents/MAHDI_TASK.md) |

See the [scope](docs/PROJECT_SCOPE.md), [task division](docs/TASK_DIVISION.md), [proposed API](docs/API_CONTRACT.md) and [milestones](docs/MILESTONES.md).

## Handoffs

At the end of each phase, run the relevant checks and create an English handoff under `handoffs/<member>/`. Commit it with your code and tests, push your own feature branch, and link the handoff and validation commands in a PR. Another member reviews the PR before merge. See [handoffs](handoffs/README.md), [team status](handoffs/STATUS.md) and the [Git workflow](docs/GIT_WORKFLOW.md).

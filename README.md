# GPSRefine

GPSRefine is a coursework project for Politecnico di Milano's 061938 Geospatial Processing course. It cleans vehicle GPS observations, builds directed road candidates and compares a nearest-road baseline with a Hidden Markov Model (HMM). The [offline notebook](examples/quickstart.ipynb) shows why the closest road can produce a disconnected sequence.

[Run both matchers](experiments/README.md) · [Results and limitations](handoffs/mahdi/2027-01-01_P3_evaluation.md) · [Submission readiness](docs/SUBMISSION_READINESS.md) · [Contributing](docs/GIT_WORKFLOW.md)

## Install and test

Use Python 3.12. From the repository root:

```sh
python -m venv .venv
# Activate .venv for your shell.
python -m pip install -e ".[dev]"
python -m pytest -q
```

The tests cover package installation, synthetic input, ingestion, cleaning, road candidates, the nearest-road baseline, Viterbi decoding, continuity metrics and experiment sampling. They run offline.

For local Rome Taxi experiments, set `GPSREFINE_DATA_DIR` to an external directory containing `taxi_february.txt`. Data setup, citation and usage terms are in [Data sources](docs/DATA_SOURCES.md). Run the [bounded local experiment](handoffs/xiang/2026-12-06_P1_gps-cleaning.md) for an aggregate-only example. The [offline integration fixture and sensitivity checks](handoffs/xiang/2026-12-12_P2_ingestion-integration-prep.md) document inputs for downstream modules.

## Match points to the nearest road

Downloading or loading OSM roads needs the optional dependency: `python -m pip install -e ".[osm]"`.

```python
from gpsrefine.baseline import nearest_road
from gpsrefine.candidates import build_candidates
from gpsrefine.cleaning import segment_and_clean
from gpsrefine.io import Bounds, read_rome_taxi
from gpsrefine.roads import download_network, load_network

# Download once, and keep the file outside Git.
area = Bounds(south=41.895, west=12.490, north=41.905, east=12.510)
download_network(area, "../rome.graphml", "2026-12-01T00:00:00Z")

network = load_network("../rome.graphml")
trace = read_rome_taxi("tests/fixtures/xiang/rome_taxi_example.txt", max_rows=9)
points = segment_and_clean(trace.points).points
candidates = build_candidates(points, network)
result = nearest_road(points, candidates)
print(result.points[["point_id", "edge_id", "distance_m", "status", "reason"]])
```

Points without a road within 50 m are kept as `unmatched`, with a reason. Road data © OpenStreetMap contributors, ODbL. See the [road candidates handoff](handoffs/shiqi/2026-12-27_P1_road-candidates.md) for details and limits.

## Team and interfaces

| Contributor | Python module ownership | Task brief |
|---|---|---|
| Xiang | Ingestion, trajectory segmentation and cleaning | [Xiang task](docs/agents/XIANG_TASK.md) |
| Shiqi | Road network, candidates and nearest-road baseline | [Shiqi task](docs/agents/SHIQI_TASK.md) |
| Mahdi | HMM, metrics and experiment notebook | [Mahdi task](docs/agents/MAHDI_TASK.md) |

See the [scope](docs/PROJECT_SCOPE.md), [task division](docs/TASK_DIVISION.md), [implemented API](docs/API_CONTRACT.md) and [milestones](docs/MILESTONES.md).

## Handoffs

At the end of each phase, run the relevant checks and create an English handoff under `handoffs/<member>/`. Commit it with your code and tests, push your own feature branch, and link the handoff and validation commands in a PR. Another member reviews the PR before merge. See [handoffs](handoffs/README.md), [team status](handoffs/STATUS.md) and the [Git workflow](docs/GIT_WORKFLOW.md).

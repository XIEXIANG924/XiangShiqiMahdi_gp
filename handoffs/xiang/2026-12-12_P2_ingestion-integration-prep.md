# Xiang trajectory integration preparation

Recorded 2026-12-12 CET. This handoff prepares the input side of P2 and accompanies the P1 integration into `main`.

## Offline handoff

The [invented Rome Taxi trace](../../tests/fixtures/xiang/rome_taxi_example.txt) and [expected point table](../../tests/fixtures/xiang/expected_points.csv) let downstream owners develop without accessing the real trace. The fixture uses invented vehicle labels, positions and timestamps. Its nine input lines give seven retained points and four segments. One swapped-axis line is rejected. The cleaning audit records one duplicate drop, one gap split and one speed flag.

```python
import pandas as pd

from gpsrefine.cleaning import segment_and_clean
from gpsrefine.io import read_rome_taxi

sample = read_rome_taxi(
    "tests/fixtures/xiang/rome_taxi_example.txt", max_rows=9, source_id="fixture"
)
result = segment_and_clean(sample.points)
for segment_id, segment in result.points.groupby("segment_id", sort=False):
    positions = segment[["longitude", "latitude"]]
    timestamps = segment["timestamp"]
    # Supply this ordered segment to the downstream module.

# A teammate can also load the verified table without running the reader.
fixture = pd.read_csv("tests/fixtures/xiang/expected_points.csv", dtype={
    "point_id": "string", "vehicle_id": "string", "segment_id": "string",
})
fixture["timestamp"] = pd.to_datetime(fixture["timestamp"], utc=True)
```

This expected table contains the shared identity, position and segment fields. `CleaningResult.points` additionally carries elapsed seconds, distance, speed and segment start reason. Use longitude before latitude when creating geometries. Use `segment_id` as the transition boundary, keep the point identifiers in matcher outputs, and account for single-observation segments in eligibility. Contract review is pending. No road or HMM integration was run.

## Line-window sampling

The reader and aggregate experiment accept a one-based `start_line`. The loader limits the number of physical lines from that position, including rejects, and keeps original point IDs and source line numbers. It skips forward sequentially, so it remains memory-bounded for far offsets. Each window is cleaned independently. Its first and last observations do not carry the full-file boundary context.

From the repository root with the package installed and `GPSREFINE_DATA_DIR` pointing to the private CRAWDAD download:

```powershell
python handoffs/xiang/p1_sample_audit.py --start-line 1 --max-rows 50000
python handoffs/xiang/p1_sample_audit.py --start-line 2000001 --max-rows 50000
```

For each window, repeat the command with `--max-gap-s 60`, then with `--max-speed-m-s 35`, then with `--speed-action drop`, changing one option from the default at a time. These runs cover physical lines 1–50,000 and 2,000,001–2,050,000 in the same source file. Both windows parsed all 50,000 lines and had zero duplicate-time drops. They had 96 and 151 vehicles with retained observations, respectively.

| Window start | Gap (s) | Speed (m/s) | Action | Retained | Gap splits | Fast event count | Segments | Single-point segments |
|---:|---:|---:|---|---:|---:|---:|---:|---:|
| 1 | 120 | 55 | flag | 50,000 | 28 | 345 | 469 | 85 |
| 1 | 60 | 55 | flag | 50,000 | 56 | 345 | 497 | 89 |
| 1 | 120 | 35 | flag | 50,000 | 28 | 586 | 710 | 146 |
| 1 | 120 | 55 | drop | 49,534 | 28 | 466 | 124 | 2 |
| 2,000,001 | 120 | 55 | flag | 50,000 | 30 | 474 | 655 | 104 |
| 2,000,001 | 60 | 55 | flag | 50,000 | 49 | 474 | 674 | 104 |
| 2,000,001 | 120 | 35 | flag | 50,000 | 30 | 982 | 1,163 | 190 |
| 2,000,001 | 120 | 55 | drop | 49,414 | 30 | 586 | 181 | 0 |

Lowering the speed threshold increases segmentation and the count of single-point segments in these windows. Drop mode uses the last retained point as its comparison anchor, which changes subsequent decisions. The default 120 s, 55 m/s, retain-and-flag configuration remains provisional. These illustrative windows are neither a random sample nor trajectory ground truth. Counts describe the chosen rules and do not measure accuracy.

## Verification

- `python -m pytest -q -W error` returned 24 passed. The added tests cover independent chunk sizes, physical line offsets with stable IDs, empty windows, and the expected downstream fixture schema.
- The eight real-input runs completed and passed input, drop and segment-step accounting. The repository records aggregate results and invented fixture rows only.
- Follow the [P1 handoff](2026-12-06_P1_gps-cleaning.md) for parsing and cleaning policies. The target for the integration branch is `main`. PR #2 previously merged the P1 implementation into `chore/phase-0-bootstrap`.

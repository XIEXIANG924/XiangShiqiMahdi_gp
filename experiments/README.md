# Comparing two road matchers

Run commands from the repository root with Python 3.12. The [quickstart](../examples/quickstart.ipynb) illustrates a switch between two nearby roads using invented points. The [P3 report](../handoffs/mahdi/2027-01-01_P3_evaluation.md) gives the measured results and review notes.

## Offline example

Install the package and test dependencies. Add the notebook packages if you want to run the example. After installation, the synthetic experiment and tests need no network or private files. Pick an unused output path for each run.

```sh
python -m pip install -e ".[dev]"
python -m pytest -q
python -m experiments.synthetic --output outputs/synthetic.json
python -m pip install matplotlib ipykernel nbconvert nbformat
python -m nbconvert --to notebook --execute examples/quickstart.ipynb --output-dir outputs --output executed.ipynb --ExecutePreprocessor.timeout=180
```

If the machine blocks kernel sockets, execute the same cells in one process. A headless plotting backend may skip displaying the figure.

```sh
python -c "from IPython.core.interactiveshell import InteractiveShell; InteractiveShell.instance().safe_execfile_ipy('examples/quickstart.ipynb', raise_exceptions=True)"
```

## Local Rome comparison

Use an authorized local copy of `taxi_february.txt` and the team's February 2014 GraphML. See [data terms and checksums](../docs/DATA_SOURCES.md) and [Xiang's baseline setup](../handoffs/xiang/2026-12-30_P2_real-baseline.md). The paths below assume both inputs are outside the clone. Change them to match your data directory.

```sh
python -m pip install -e ".[osm]"
python -m experiments.compare --data-dir ../data --network ../rome-central-20140228.graphml --sensitivity --output outputs/rome.json
```

The command runs the continuous 300-point case first. It then samples each of two 50,000-line windows, applying the default cleaner and three alternatives. Omit `--sensitivity` to run only the default settings. To run these default comparisons inside the notebook, set `GPSREFINE_DATA_DIR` and `GPSREFINE_NETWORK` in the kernel environment and enable `RUN_ROME` in a local copy. Leave the committed notebook free of outputs.

Use Xiang's exact file for the published comparison. The expected GraphML SHA-256 is `f52751a960f206951efd20ee59e0a8ca90e0ce739824d8382df185f988d1c735`. The loader checks the snapshot date. Check the recorded hash before treating a run as an exact replication. A separately serialized graph can have a different hash.

For an independent reconstruction only, `prepare_roads.py` accepts a local Overpass XML export **already filtered** to OSMnx drive ways with all referenced nodes, covering the road box plus at least 500 m. The date must be the actual historical query timestamp. The XML export's server timestamp alone cannot verify it. This script clips, simplifies and projects the graph. It refuses to overwrite an existing cache.

```sh
python -m experiments.prepare_roads ../roads.osm cache/rebuilt.graphml --snapshot 2014-02-28T23:59:59Z
```

## Using the matchers

With a cleaned, chronologically ordered table `points` and a prepared EPSG:32633 directed graph `graph`, compute candidates once. Keep the vehicle and segment boundaries intact. Split after any spatially omitted observations, as in `contiguous_sample`.

```python
from gpsrefine.baseline import nearest_road
from gpsrefine.candidates import build_candidates
from gpsrefine.hmm import HMMConfig, match_hmm
from gpsrefine.metrics import evaluate

model = HMMConfig(sigma_m=10, beta_m=20, max_route_m=1000)
candidates = build_candidates(points, graph)
nearest = nearest_road(points, candidates)
hmm = match_hmm(points, candidates, graph, model)
for result in (nearest, hmm):
    print(evaluate(points, result, graph, max_route_m=model.max_route_m))
```

The HMM rewards small point-to-road distances and penalizes differences between directed route length and geodesic GPS displacement. A forward step along one edge uses the difference between offsets. Other steps include the rest of the starting edge, the shortest directed path between nodes and the offset on the final edge. Each additional 20 m of route mismatch costs one log-score unit with the default settings. These parameters are illustrative.

When a point lacks candidates, the decoder closes the current path. If no feasible predecessor survives, it starts again and records why. Both methods count a snapped singleton toward point coverage. It contributes no transition. A baseline segment marked matched can still contain infeasible steps, so compare the pair metrics.

**Data credits.** Bracciale et al., [CRAWDAD roma/taxi](https://doi.org/10.15783/C7QC7M), release 2014-07-17. Roads © [OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright). Keep trajectories, identifiers, per-point results, road caches and executed notebooks outside Git.

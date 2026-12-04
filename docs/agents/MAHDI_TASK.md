# Mahdi independent implementation brief

Work after the Phase 0 review. Use branch `feature/mahdi-hmm-evaluation` from the reviewed `main`.

## Objective

Implement an explainable log-space HMM and Viterbi decoder, shared evaluation semantics and a reproducible experiment. Start with invented segments and candidate graphs matching [the contract](../API_CONTRACT.md).

## Owned files

`src/gpsrefine/hmm.py`, `src/gpsrefine/metrics.py`, `tests/test_hmm_metrics.py`, invented inference fixtures, `experiments/`, `examples/quickstart.ipynb` and `handoffs/mahdi/`. Coordinate shared configuration changes. Leave data cleaning, graph loading, candidate generation and baseline implementations to their owners.

## Build and validate

- Use Xiang segments and Shiqi edge candidates, shared emission score and directed graph. Compute transition log scores from feasible network distance versus observed displacement. Bound routing work and distinguish unreachable states and missing candidates.
- Write Viterbi dynamic programming and backtracking with deterministic tie handling. Define the treatment of one-point or broken sequences explicitly. Return per-point reason and segment status.
- Compare the baseline and HMM on identical eligible inputs. Report residuals, matched counts, connected transitions and runtime with denominators. Use invented reference tracks and a fixed seed for claims about synthetic position error.
- Test the expected Viterbi path, ties, disconnected transitions, no candidates and single-point segments. Run `python -m pip install -e ".[dev]"`, `python -m pytest -q tests/test_hmm_metrics.py` and `python -m pytest -q`. Later, document an exact notebook execution command with a no-network fixture mode and an optional authorized data run.

## PR acceptance

A real test shows the decoder following the expected synthetic path. The notebook and reporting requirements are completed in the integration and experiment phases. Add `handoffs/mahdi/YYYY-MM-DD_P1_hmm-metrics.md` from the [template](../../handoffs/TEMPLATE.md), with actual tests, expected inputs and known limits. Commit your own changes, push your branch, open a PR linking your handoff and request teammate review. Repeat each phase.

# Offline test suite

Run `python -m pip install -e ".[dev]"` and `python -m pytest -q` from the repository root. The integrated suite contains 80 cases covering installation, parsing, cleaning, candidates, baseline matching, HMM/Viterbi, routing, metrics and experiment sampling. Fixtures are invented and tests run offline.

The Viterbi checks include an exhaustive small-path oracle. Experiment tests check spatial re-entry splits and reproducible synthetic error metrics. Real-data validation is opt-in through `experiments.compare` and the scripts in `handoffs/xiang/`. Keep private trajectories and per-point output local. See [submission readiness](../docs/SUBMISSION_READINESS.md) for clean-install and notebook evidence.

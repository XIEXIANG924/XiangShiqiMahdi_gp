# Test scaffold

Run `python -m pip install -e ".[dev]"` and `python -m pytest -q`. Phase 0 tests check package installation and the structure of the shared synthetic fixture. They make no claim about processing algorithms. The Phase 1 owner adds module tests using invented data and offline road fixtures. Keep real trace checks opt-in and out of shared test outputs.

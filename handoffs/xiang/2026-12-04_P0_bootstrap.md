# Phase 0 repository bootstrap

- Date: 2026-12-04 CET
- Owner: project lead Xiang
- Branch: `chore/phase-0-bootstrap`
- Status: awaiting peer review
- Commit and PR: see the enclosing Git history and [repository pull requests](https://github.com/XIEXIANG924/XiangShiqiMahdi_gp/pulls).

## Scope

Read the provider notice, inspect a bounded sample, verify archive equivalence and propose the repository interfaces, phase plan and individual handoffs. The bootstrap includes no matching algorithm. The source datasets remain outside the clone.

## Evidence and how to run

The audit inspected 1,024 leading records and streamed SHA-256 over compressed member and extracted text. See [data sources](../../docs/DATA_SOURCES.md) for exact evidence and its limits. The connector reported an empty remote with intended default ref `main`. The clone also reported it as empty.

For package verification run the installation and pytest commands in the [README](../../README.md). On Python 3.12.7 and pytest 7.4.4, the initial pip editable build failed because setuptools interpreted curly braces in the host sandbox temporary path as variable syntax. To verify the same editable packaging path, the setuptools backend built the editable wheel with a repository-local ignored scratch directory. Pip installed that wheel offline, and `python -m pytest -q` in the verification environment reported 2 passed. The tests exercise package installation and the invented fixture. All internal Markdown links resolved, and git check-ignore confirmed the data, archive, environment, credential and cache examples are excluded.

The Phase 0 build did not require geospatial dependencies. Installed local versions inspected for later compatibility were pandas 2.3.0, numpy 2.0.2, pyproj 3.7.2, shapely 2.1.2, geopandas 1.0.1, networkx 3.2.1 and osmnx 2.0.6. These observations are not a dependency lock.

## Next owners

Read the three task briefs in [task division](../../docs/TASK_DIVISION.md) and review the [API draft](../../docs/API_CONTRACT.md). Confirm team access, proposed CRS and OSM study extent, segment policy and metric denominators before integration.

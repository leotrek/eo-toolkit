# Contributing

Thank you for contributing to eo-toolkit, maintained by LeoTrek AI GmbH.
Read the code of conduct and architecture notes before starting.

## Setup and issue discussion

Use Python 3.11+ and a virtual environment. Install with
`python -m pip install -e '.[dev]'`, then run `pre-commit install`.
Browse public GitHub issues, select a scoped issue and comment with your intended
approach. Discuss new APIs, algorithms and dependencies in an issue before a
substantial implementation. Do not assume an issue is assigned until agreed.
Use branches such as `feat/123-window-validation`, `fix/123-nodata`, or
`docs/123-onboarding`.

## Standards

Use Ruff formatting/linting and public API type hints checked by Mypy. Keep I/O
in `io`, domain behavior in the relevant namespace, and CLI presentation in `cli`.
Preserve geospatial metadata and handle nodata explicitly. Avoid unnecessary
allocations, hardcoded paths, credentials and hardware assumptions. Keep the
project independent of proprietary LeoTrek components. Document new dependencies
and their rationale, licensing and platform impact. Attribute external algorithms
and datasets with sources and applicable licenses; do not copy incompatible code.

## Verification and pull requests

Every contribution needs tests and appropriate documentation. Generate small,
deterministic fixtures locally; tests must not need network access, external
satellite data, GPUs or credentials. Cover errors as well as normal behavior and
verify CRS, transform and nodata for raster operations.

Before requesting review run `pytest`, `ruff check .`, `ruff format --check .`,
`mypy src/eo_toolkit`, and `python -m build`. Describe the problem, final behavior,
issue reference and validation in the PR. Update examples, API documentation and
CHANGELOG.md when behavior changes. Keep unrelated changes separate. Maintainers
review compatibility, resource use and scope before merging.

## Contribution licensing

By intentionally submitting a contribution, you agree that it is provided under
Apache License 2.0, subject to the LICENSE terms. Confirm you have the right to
submit it and retain required attribution notices. Public release of this
repository remains subject to LeoTrek AI GmbH approval.

## Twelve parallel contributions

The [roadmap](docs/roadmap.md) defines complete, independently usable capabilities.
Contributors can work on different issues simultaneously. An implementation must
not require completion of any other open issue or depend on eo-models, eo-workflows,
any other LeoTrek repository or proprietary service. Use the existing foundation
or established third-party libraries directly; limited private adapter duplication
is acceptable.

Your issue assigns separate implementation, tests/fixtures, examples and documentation
paths. Keep routine changes within those boundaries. Avoid shared initialization,
central CLI, global fixtures/configuration, workflows and pyproject edits. Put optional
dependencies in contribution-local requirements files as described in
[development](docs/development.md); keep the base install lightweight. Run the assigned
tests independently in a clean environment as well as the full required checks.
Document explicit input/output contracts and use the shared
[geospatial conventions](docs/architecture.md). Planned APIs are not implemented features.

For a first contribution, start with the guided array APIs and synthetic tests in
issues [#6](https://github.com/leotrek/eo-toolkit/issues/6) or
[#11](https://github.com/leotrek/eo-toolkit/issues/11). Their `beginner` labels mark
accessible entry steps; completing the full capability remains intermediate work.

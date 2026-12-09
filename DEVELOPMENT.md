# How to work on Scorify

Scorify uses [uv](https://docs.astral.sh/uv/) for packaging and development. To set up a development environment:

    uv sync

This creates `.venv/` with scorify installed in editable mode, plus the dev dependencies.

## Tests

    uv run pytest

To run one test and drop into the debugger on failure:

    uv run pytest -k <TEST_NAME> --pdb

To check that the lowest declared dependency versions still work:

    uv run --isolated --python 3.10 --resolution lowest-direct pytest

## Dependencies

Add or remove runtime dependencies with `uv add` / `uv remove` (dev-only ones with `--dev`). Commit the updated `uv.lock`.

## Releasing

1. Bump the version: `uv version <new-version>` (this updates `pyproject.toml` and `uv.lock`).
2. Commit and push to `main`.
3. Tag the commit with the same version, optionally prefixed with `v` (for example `v2026.12.09`), and push the tag.

Pushing the tag runs `.github/workflows/publish-pypi.yml`, which checks that the tag matches the package version, runs the tests, builds, and publishes to PyPI with trusted publishing.

## Type checking

    uv run ty check

CI runs this on `src/` and `tests/`. Where `ty` flags a known bug that has an open issue, the line has a `# ty: ignore[...]` comment that names the issue; remove it when fixing the bug.

## Linting and formatting

    uv run ruff check
    uv run ruff format

CI fails if either would change anything.

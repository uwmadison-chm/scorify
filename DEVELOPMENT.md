# How to work on Scorify

Scorify uses [uv](https://docs.astral.sh/uv/) for packaging and development. To set up a development environment:

    uv sync

This creates `.venv/` with scorify installed in editable mode, plus the dev dependencies.

## Tests

    uv run pytest

To run one test and drop into the debugger on failure:

    uv run pytest -k <TEST_NAME> --pdb

To check that the lowest declared dependency versions still work:

    uv run --isolated --python 3.11 --resolution lowest-direct pytest

## Dependencies

Add or remove runtime dependencies with `uv add` / `uv remove` (dev-only ones with `--dev`). Commit the updated `uv.lock`.

## Releasing

The version lives only in `pyproject.toml`. `scorify.__version__` and `--version` read it from the installed package metadata.

1. Bump the version: `uv version 2026.12.09` (this updates `pyproject.toml` and `uv.lock`).
2. Commit and push to `main`, and wait for CI to pass.
3. On GitHub, create a release (Releases → Draft a new release) with a new tag named for the version, e.g. `2026.12.09`, targeting that commit, and publish it. Or from the command line:

        gh release create 2026.12.09 --generate-notes

Publishing the release does two things:

- It runs `.github/workflows/publish-pypi.yml`, which checks that the tag matches the package version (as PEP 440 versions, so `2026.12.09` matches `2026.12.9`; a leading `v` is also accepted), runs the tests, builds, and publishes to PyPI with trusted publishing. PyPI and `--version` show the normalized form, `2026.12.9`.
- Zenodo archives the release and mints a new DOI version. Zenodo takes author and title metadata from `CITATION.cff`.

Pushing a bare tag without creating a release does neither.

## Type checking

    uv run ty check

CI runs this on `src/` and `tests/`. Where `ty` flags a known bug that has an open issue, the line has a `# ty: ignore[...]` comment that names the issue; remove it when fixing the bug.

## Linting and formatting

    uv run ruff check
    uv run ruff format

CI fails if either would change anything.

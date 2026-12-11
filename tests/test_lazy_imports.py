"""
The heavy dependencies (openpyxl, numpy, pandas, scipy) should only load when
a command needs them, so --help and CSV scoring stay fast.
"""

import subprocess
import sys
from pathlib import Path

import pytest

INPUT = Path(__file__).parent / "input"
HEAVY = ["openpyxl", "numpy", "pandas", "scipy", "importlib.metadata"]


def loaded_modules(code: str) -> set[str]:
    # List the modules on stderr; the code under test may write to stdout.
    script = f"{code}\nimport sys\nprint('\\n'.join(sys.modules), file=sys.stderr)"
    result = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=True
    )
    return set(result.stderr.split())


@pytest.mark.parametrize(
    "module",
    [
        "scorify",
        "scorify.api",
        "scorify.cli.score_data",
        "scorify.cli.score_multi",
        "scorify.cli.reliability",
    ],
)
def test_import_skips_heavy_modules(module):
    loaded = loaded_modules(f"import {module}")
    assert not loaded.intersection(HEAVY)


def test_csv_scoring_skips_heavy_modules():
    args = [str(INPUT / "001_scoresheet.csv"), str(INPUT / "001_data.csv")]
    code = f"from scorify.cli import score_data\nscore_data.main({args!r})"
    loaded = loaded_modules(code)
    assert not loaded.intersection(HEAVY)

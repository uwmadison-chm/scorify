"""End-to-end tests for the reliability command-line tool."""

import subprocess
import sys

import pytest

from scorify.cli import reliability
from scorify.errors import FileError

EXAMPLE_REPORT = [
    ["mean", "stdev", "alpha"],
    ["m", "4.2381", "2.5431", "0.7010"],
    ["omit", "item1", "4.5000", "2.5000", "0.8185"],
    ["omit", "item2", "4.0714", "2.5203", "0.7265"],
    ["omit", "item3", "4.1429", "2.5873", "0.1290"],
    ["participant", "measure", "mahalanobis", "p"],
    ["a", "m", "2.0218", "0.5679"],
    ["b", "m", "1.1247", "0.7711"],
    ["c", "m", "3.9491", "0.2670"],
    ["d", "m", "2.3148", "0.5097"],
    ["e", "m", "0.8637", "0.8342"],
    ["f", "m", "4.9756", "0.1736"],
    ["g", "m", "2.7503", "0.4317"],
]


@pytest.fixture
def example_args(pytestconfig):
    examples = pytestconfig.rootpath / "examples"
    return [
        str(examples / "test_alpha_scoresheet.csv"),
        str(examples / "test_alpha_data.csv"),
    ]


def words(text):
    return [line.split() for line in text.splitlines() if line.strip()]


def test_writes_report_to_output_file(example_args, tmp_path):
    out = tmp_path / "report.txt"
    reliability.main([*example_args, f"--output={out}"])
    assert words(out.read_text()) == EXAMPLE_REPORT


def test_command_prints_report(example_args):
    # Run it the way a user does, in its own process
    result = subprocess.run(
        [sys.executable, "-m", "scorify.cli.reliability", *example_args],
        capture_output=True,
        text=True,
        check=True,
    )
    assert words(result.stdout) == EXAMPLE_REPORT
    assert "Traceback" not in result.stderr


def test_missing_datafile(example_args):
    with pytest.raises(FileError, match=r"Can't open .*missing\.csv"):
        reliability.main([example_args[0], "missing.csv"])

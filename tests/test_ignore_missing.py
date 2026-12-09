"""Tests for --ignore-missing in score_data and score_multi."""

import pytest

from scorify import api
from scorify.cli import score_data, score_multi
from scorify.errors import ScorifyError, ScoringError

SCORESHEET = """layout,header
layout,data
score,id
score,a,m
score,b,m
measure,m_mean,mean_imputed(m)
"""

# No column b
DATA = "id,a\n1,3\n2,5\n"

EXPECTED = "id,a: m,b: m,m_mean\r\n1,3,,3\r\n2,5,,5\r\n"


@pytest.fixture
def inputs(tmp_path):
    scoresheet = tmp_path / "scoresheet.csv"
    scoresheet.write_text(SCORESHEET)
    data = tmp_path / "data.csv"
    data.write_text(DATA)
    return str(scoresheet), str(data)


def test_missing_column_is_an_error_by_default(inputs):
    with pytest.raises(ScoringError):
        api.score(*inputs)


def test_score_data_ignore_missing(inputs, tmp_path):
    out = tmp_path / "out.csv"
    score_data.main([*inputs, "--ignore-missing", f"--output={out}"])
    assert out.read_bytes() == EXPECTED.encode()


def test_score_multi_ignore_missing(inputs, tmp_path):
    scoresheet, data = inputs
    multi = tmp_path / "multi.csv"
    multi.write_text("id\n1\n")
    out = tmp_path / "out{id}.csv"
    with pytest.raises(ScorifyError, match="could not be scored"):
        score_multi.main([str(multi), scoresheet, data, str(out)])
    score_multi.main([str(multi), scoresheet, data, str(out), "--ignore-missing"])
    assert (tmp_path / "out1.csv").read_bytes() == EXPECTED.encode()

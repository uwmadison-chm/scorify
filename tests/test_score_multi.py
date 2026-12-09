import pytest

from scorify.cli import score_multi
from scorify.errors import FileError, ScorifyError

from .base import from_subdir


def test_help(capsys):
    with pytest.raises(SystemExit):
        score_multi.main(["--help"])
    out, _err = capsys.readouterr()
    assert "usage:" in out


def test_version(capsys):
    with pytest.raises(SystemExit):
        score_multi.main(["--version"])
    out, _err = capsys.readouterr()
    assert "Scorify" in out


def test_missing_multifile():
    with pytest.raises(FileError, match=r"Can.t open missing\.csv"):
        score_multi.main(["missing.csv", "missing.csv", "missing.csv", "missing.csv"])


def test_success(pytestconfig, tmp_path):
    data_dir = pytestconfig.rootpath / "tests" / "multi"
    multi_arg = data_dir / "success.csv"
    scoresheet_arg = data_dir / "score_{instrument}.csv"
    data_arg = data_dir / "data_{event}.csv"
    out_arg = tmp_path / "scored_{instrument}_{event}.csv"
    score_multi.main([f"{multi_arg}", f"{scoresheet_arg}", f"{data_arg}", f"{out_arg}"])
    multi_lines = multi_arg.read_text().splitlines()
    # Account for the header row
    score_commands_count = len(multi_lines) - 1
    assert score_commands_count == len(list(tmp_path.glob("*.csv")))


# More tests??


def test_bad_scoresheet_does_not_stop_the_batch(tmp_path, caplog):
    inputs = from_subdir("input", "")
    multi = tmp_path / "multi.csv"
    multi.write_text(
        "id,ss,data\n"
        "1,002_broken_scoresheet.csv,001_data.csv\n"
        "2,001_scoresheet.csv,001_data.csv\n"
    )
    out = tmp_path / "out{id}.csv"
    with pytest.raises(ScorifyError, match=r"1 file\(s\) could not be scored"):
        score_multi.main(
            [str(multi), f"{inputs}/{{ss}}", f"{inputs}/{{data}}", str(out)]
        )
    assert "Line 12" in caplog.text
    assert not (tmp_path / "out1.csv").exists()
    assert (tmp_path / "out2.csv").exists()

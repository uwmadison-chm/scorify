from pathlib import Path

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


def write_inputs(tmp_path):
    """A scoresheet whose output name uses {event}, and one data file per event."""
    (tmp_path / "ss.csv").write_text(
        'layout,header\nlayout,data\nscore,ppt\nscore,q1,a,,{event}_q1\nmeasure,r,"ratio(a,a)"\n'
    )
    (tmp_path / "data_t1.csv").write_text("ppt,q1\n1,2\n2,0\n")
    (tmp_path / "data_t2.csv").write_text("ppt,q1\n1,4\n")
    multi = tmp_path / "multi.csv"
    multi.write_text("event\nt1\nt2\n")
    return [
        str(multi),
        str(tmp_path / "ss.csv"),
        str(tmp_path / "data_{event}.csv"),
        str(tmp_path / "out_{event}.csv"),
    ]


def test_formats_output_headers(tmp_path):
    score_multi.main(write_inputs(tmp_path))
    assert (tmp_path / "out_t1.csv").read_text().splitlines()[0] == "ppt,t1_q1,r"
    assert (tmp_path / "out_t2.csv").read_text().splitlines()[0] == "ppt,t2_q1,r"


def test_no_format_headers(tmp_path):
    score_multi.main([*write_inputs(tmp_path), "--no-format-headers"])
    header = (tmp_path / "out_t1.csv").read_text().splitlines()[0]
    assert header == "ppt,{event}_q1,r"


def test_nans_as(tmp_path):
    score_multi.main([*write_inputs(tmp_path), "--nans-as=NA"])
    # 0/0 is NaN
    assert (tmp_path / "out_t1.csv").read_text().splitlines()[2] == "2,0,NA"


def test_dry_run_writes_nothing(tmp_path):
    score_multi.main([*write_inputs(tmp_path), "--dry-run"])
    assert not list(tmp_path.glob("out_*"))


def test_sheet_template(tmp_path):
    inputs = from_subdir("input", "")
    multi = tmp_path / "multi.csv"
    multi.write_text("sheet\n0\n1\n")
    score_multi.main(
        [
            str(multi),
            f"{inputs}/003_scoresheet.xlsx",
            f"{inputs}/003_data.xlsx",
            str(tmp_path / "out{sheet}.csv"),
            "--sheet={sheet}",
        ]
    )
    for sheet, expected in [("0", "003_expected.csv"), ("1", "004_expected.csv")]:
        actual = (tmp_path / f"out{sheet}.csv").read_text().splitlines()
        assert actual == Path(from_subdir("input", expected)).read_text().splitlines()


def test_unexpected_error_does_not_stop_the_batch(tmp_path, monkeypatch, caplog):
    real_score = score_multi.api.score

    def score(scoresheet, data, **kwargs):
        if data.name == "data_t1.csv":
            raise RuntimeError("a bug")
        return real_score(scoresheet, data, **kwargs)

    monkeypatch.setattr(score_multi.api, "score", score)
    with pytest.raises(ScorifyError, match=r"1 file\(s\) could not be scored"):
        score_multi.main(write_inputs(tmp_path))
    assert "Unexpected error scoring" in caplog.text
    assert "RuntimeError: a bug" in caplog.text
    assert not (tmp_path / "out_t1.csv").exists()
    assert (tmp_path / "out_t2.csv").exists()

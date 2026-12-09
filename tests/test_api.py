import io
import shutil

import pytest

import scorify
from scorify import api
from scorify.errors import FileError, ScoresheetError, ScorifyError, ScoringError
from scorify.files import read_rows

from .base import from_subdir


def test_score_matches_expected_output():
    scored = scorify.score(
        from_subdir("input", "001_scoresheet.csv"), from_subdir("input", "001_data.csv")
    )
    out = io.StringIO(newline="")
    api.write_scored(scored, out)
    with open(from_subdir("input", "001_expected.csv"), newline="") as f:
        assert out.getvalue() == f.read()


def test_scoresheet_errors_raise_with_file_name():
    path = from_subdir("input", "002_broken_scoresheet.csv")
    with pytest.raises(ScoresheetError) as e:
        api.load_scoresheet(path)
    assert path in str(e.value)
    assert "Line 12" in str(e.value)


def test_missing_file_raises_file_error(tmp_path):
    with pytest.raises(FileError, match="Can't open"):
        read_rows(tmp_path / "nope.csv")


def test_uppercase_xlsx_is_read_as_excel(tmp_path):
    upper = tmp_path / "DATA.XLSX"
    shutil.copy(from_subdir("input", "003_data.xlsx"), upper)
    rows = list(read_rows(upper))
    assert rows == list(read_rows(from_subdir("input", "003_data.xlsx")))


def test_xls_gets_a_clear_error(tmp_path):
    old = tmp_path / "data.xls"
    old.write_bytes(b"not really excel")
    with pytest.raises(FileError, match=r"\.xls files aren't supported"):
        read_rows(old)


def test_missing_excel_sheet(tmp_path):
    with pytest.raises(FileError, match="no sheet 99"):
        read_rows(from_subdir("input", "003_data.xlsx"), sheet=99)


def test_missing_column_message_is_readable(tmp_path):
    sheet = tmp_path / "ss.csv"
    sheet.write_text("layout,header\nlayout,data\nscore,ppt\nscore,q9,m\n")
    data = tmp_path / "data.csv"
    data.write_text("ppt,q1\n1,2\n")
    with pytest.raises(ScoringError) as e:
        api.score(sheet, data)
    message = str(e.value)
    assert message == "Can't find 'q9' in data columns.\nPossible values: ppt, q1"
    assert isinstance(e.value, ScorifyError)


def test_load_exclusions_from_file_with_only_exclude_lines(tmp_path):
    path = tmp_path / "exclusions.csv"
    path.write_text("exclude,ppt,9999\nexclude,ppt,0000\n")
    exclusions = api.load_exclusions(path)
    assert [(e.column, e.value) for e in exclusions] == [
        ("ppt", "9999"),
        ("ppt", "0000"),
    ]

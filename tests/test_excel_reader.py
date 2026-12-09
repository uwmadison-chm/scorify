import openpyxl
import pytest
from openpyxl.styles import Font

from scorify import api
from scorify.errors import ScoresheetError
from scorify.files import read_rows

SCORESHEET_ROWS = [
    ["layout", "header"],
    ["layout", "data"],
    ["score", "ppt"],
    ["score", "q1", "a"],
    ["measure", "m", "mean(a)"],
]


def write_xlsx(path, rows):
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    workbook.save(path)
    return path


def test_line_num_matches_row_number(tmp_path):
    path = write_xlsx(tmp_path / "rows.xlsx", [["a"], ["b"], ["c"]])
    reader = read_rows(path)
    assert reader.line_num == 0
    seen = [(row, reader.line_num) for row in reader]
    assert seen == [(["a"], 1), (["b"], 2), (["c"], 3)]


def test_cells_become_strings(tmp_path):
    path = write_xlsx(tmp_path / "cells.xlsx", [["a", 1, None, 2.5]])
    assert list(read_rows(path)) == [["a", "1", "", "2.5"]]


@pytest.mark.parametrize("suffix", [".csv", ".xlsx"])
def test_scoresheet_error_reports_real_line(tmp_path, suffix):
    rows = [["layout", "header"], ["layout", "data"], ["score", "ppt"], ["bogus", "x"]]
    path = tmp_path / f"ss{suffix}"
    if suffix == ".xlsx":
        write_xlsx(path, rows)
    else:
        path.write_text("\n".join(",".join(r) for r in rows) + "\n")
    with pytest.raises(ScoresheetError) as e:
        api.load_scoresheet(path)
    assert e.value.errors == ["Line 4: I don't understand bogus"]


def test_xlsx_blank_formatted_rows_are_skipped(tmp_path):
    ss = write_xlsx(tmp_path / "ss.xlsx", SCORESHEET_ROWS)
    data = write_xlsx(tmp_path / "data.xlsx", [["ppt", "q1"], [1, 2], [3, 4]])
    # A formatted but empty cell makes openpyxl report rows down to row 8
    workbook = openpyxl.load_workbook(data)
    workbook.active["B8"].font = Font(bold=True)
    workbook.save(data)
    assert workbook.active.max_row == 8

    scored = api.load_data(data, api.load_scoresheet(ss))
    assert [row["ppt"] for row in scored] == ["1", "3"]


def test_csv_trailing_blank_lines_are_skipped(tmp_path):
    ss = write_xlsx(tmp_path / "ss.xlsx", SCORESHEET_ROWS)
    data = tmp_path / "data.csv"
    data.write_text("ppt,q1\n1,2\n\n,\n3,4\n\n\n")
    scored = api.load_data(data, api.load_scoresheet(ss))
    assert [row["ppt"] for row in scored] == ["1", "3"]
